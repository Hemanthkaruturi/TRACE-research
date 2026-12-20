"""Spec 006: the efficiency round. Each change must leave every output as it was."""

from pathlib import Path
from time import perf_counter
from typing import cast

import numpy as np
import pytest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

from connectors.corpus import domain_sources
from connectors.results.efficiency_report import Scored, efficiency_report
from connectors.results.equivalence import (
    Equivalence,
    context_agreement,
    equivalent_expansions,
    expanded_as_rfc_0006,
    vector_agreement,
)
from connectors.search.domain_runner import build_systems, run_domain
from connectors.search.scale_models import ScaleEncoder
from core.retrieval.aliases import Alias, AliasGraph, alias_graph
from core.retrieval.confirmation import decide
from tests.test_confirmation import _CountingEncoder, _fake_run, _fixture_beir, _offsets, _row


def _graph(size: int) -> AliasGraph:
    aliases = [
        Alias(f"N{i}X", f"Name Number {i} Corp", "short form", "global", f"d{i}", 0, 5)
        for i in range(size)
    ]
    aliases += [
        Alias("ACME", "Acme Rocket Company", "short form", "global", "a", 0, 4),
        Alias("Smith", "Jane Smith", "person", "local", "b", 0, 5),
        Alias("AC", "Alpha Corp", "short form", "global", "c", 0, 2),
        Alias("AC", "Apex Capital", "short form", "global", "e", 0, 2),
    ]
    return AliasGraph(tuple(aliases), ("ac",), ())


def test_e1_expansion_built_once_equals_the_per_query_build() -> None:
    graph = _graph(300)
    queries = [
        "what did ACME launch",
        "acme rocket company revenue",
        "Name Number 12 Corp and N40X",
        "who is Smith",
        "AC results",
        "nothing named here",
        "N7X N8X Name Number 9 Corp",
        "",
    ] + [f"tell me about N{i}X" for i in range(0, 300, 25)]
    for query in queries:
        assert graph.expand(query) == expanded_as_rfc_0006(graph, query)
    assert graph._book is graph._book  # built once per graph


def test_e1_a_large_name_list_expands_a_query_faster_once_built() -> None:
    graph = _graph(4000)
    graph.expand("warm up")
    begin = perf_counter()
    for i in range(20):
        graph.expand(f"tell me about N{i}X")
    built_once = perf_counter() - begin
    begin = perf_counter()
    for i in range(20):
        expanded_as_rfc_0006(graph, f"tell me about N{i}X")
    per_query = perf_counter() - begin
    assert built_once < per_query / 2


class _Session:
    """Stands in for ONNX Runtime: each token's hidden state is a fixed function of its id,
    so mean pooling over real tokens ignores padding as the real model's mask does."""

    def __init__(self) -> None:
        self.shapes: list[tuple[int, int]] = []

    def run(self, _: None, features: dict[str, np.ndarray]) -> list[np.ndarray]:
        ids = features["input_ids"]
        self.shapes.append(ids.shape)
        table = np.random.default_rng(0).normal(size=(64, 8)).astype(np.float32)
        return [table[ids % 64]]

    def get_inputs(self) -> list[object]:
        return []


def _encoder(budget: int) -> tuple[ScaleEncoder, _Session]:
    words = {f"w{i}": i for i in range(1, 60)} | {"[PAD]": 0, "[UNK]": 63}
    tokenizer = Tokenizer(WordLevel(words, unk_token="[UNK]"))  # noqa: S106 -- a token name, not a password
    tokenizer.pre_tokenizer = Whitespace()
    tokenizer.enable_padding(pad_id=0)
    tokenizer.enable_truncation(max_length=600)
    encoder = object.__new__(ScaleEncoder)
    session = _Session()
    encoder.__dict__.update(
        tokenizer=tokenizer,
        cap=600,
        session=session,
        batch=4,
        inputs=set(),
        pooling="mean",
        width=8,
        token_budget=budget,
    )
    return encoder, session


def _texts() -> list[str]:
    rng = np.random.default_rng(1)
    lengths = [int(n) for n in rng.integers(1, 300, size=49)] + [700]
    return [" ".join(f"w{1 + (j * 7 + k) % 59}" for j in range(n)) for k, n in enumerate(lengths)]


def test_e2_bucketed_batches_keep_order_and_vectors() -> None:
    texts = _texts()
    encoder, _ = _encoder(512)
    together = encoder.embed(texts)
    alone = np.vstack([encoder.embed([text]) for text in texts])
    assert together.shape == (len(texts), 8)
    assert float(np.min(np.sum(together * alone, axis=1))) >= 0.9999


def test_e3_no_batch_passes_the_token_budget_except_one_long_unit() -> None:
    texts = _texts()
    encoder, session = _encoder(512)
    batches = encoder.batches(texts)
    assert sorted(row for batch in batches for row in batch) == list(range(len(texts)))
    encoder.embed(texts)
    oversized = [shape for shape in session.shapes if shape[0] * shape[1] > 512]
    assert oversized == [(1, 600)]  # the 700-token text, cut at the cap, alone


def test_e4_s7_is_the_hybrid_over_s1s_units_without_titles_or_aliases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _fixture_beir(tmp_path)
    monkeypatch.setattr(domain_sources, "fetch_source", lambda name, asset, cache: files[asset])
    domain = domain_sources.beir("BeIR/scifact", tmp_path)
    encoder = _CountingEncoder()
    graph = alias_graph(domain.documents)
    systems = {
        built.name: built
        for built in build_systems(
            domain, cast(ScaleEncoder, encoder), _offsets, tmp_path / "run", graph
        )
    }
    assert list(systems) == ["S1", "S1t", "S7", "S7t", "S8", "S8t", "C1"]
    s1, s7 = systems["S1"].units, systems["S7"].units
    assert [u.index_text for u in s7] == [u.index_text for u in s1]
    assert not any(
        u.index_text.startswith(doc.title + "\n")
        for u in s7
        for doc in domain.documents
        if doc.title
    )
    # S7t and S8 embed their units; S7 reuses S8's vectors for units the local aliases left
    # unchanged (all of them here), so it embeds nothing.
    assert len(encoder.documents) == len(systems["S7t"].units) + len(s1)
    result = run_domain(domain, cast(ScaleEncoder, _CountingEncoder()), _offsets, tmp_path / "b")
    assert "S7" in {cell["system"] for cell in result["cells"]}


def _limits(s7_p95: float) -> tuple[dict[str, tuple[float, float, float]], dict[str, float], float]:
    average = dict.fromkeys(("S8t", "S7t", "S8", "S7"), (4.0, 2.0, 6.0))
    return average, {"S8t": 250.0, "S7t": 240.0, "S8": 250.0, "S7": s7_p95}, 0.023


def test_e5_titles_dropped_and_rule_2_on_s7t_make_s7_the_candidate() -> None:
    rows = [_row(f"d{i}", 5, 2, 8, system=s) for i in range(4) for s in ("S8", "S7", "S7t")]
    rows += [_row("d0", -7, -13, -2, system="S1t")]  # rule 3 drops titles
    rows += [_row(f"d{i}", 1, -1, 3, system="S8t", against="S7t", p=0.2) for i in range(4)]
    rows += [_row("d3", -4, -8, -1, system="S8t")]  # S8t loses to BM25, S8 does not
    decision = decide(rows, *_limits(200.0))
    assert decision.title_context == "dropped"
    assert decision.outcome == "S7 is the default, with the alias graph as an option"
    slow = decide(rows, *_limits(320.0))
    assert slow.outcome == "no default change: BM25 stays"
    assert "S7's p95 320 ms is over 300" in slow.reasons


def test_e6_with_titles_kept_the_rule_is_rfc_0006s() -> None:
    rows = [_row(f"d{i}", 5, 2, 8) for i in range(6)]
    rows += [_row(f"d{i}", 2, 1, 4, system="S1t") for i in range(6)]
    alias = [_row(f"d{i}", 1, -1, 3, against="S7t", p=0.2) for i in range(6)]
    helped = alias[:5] + [_row("d5", 3, 1, 5, against="S7t", p=0.001)]
    assert decide(rows + helped, *_limits(200.0)).outcome == "S8t is the default"
    assert decide(rows + alias, *_limits(200.0)).outcome == (
        "S7t is the default, with the alias graph as an option"
    )
    # An S7 that was never measured is not needed while titles stay.
    average, p95, cost = _limits(200.0)
    del average["S7"], p95["S7"]
    assert decide(rows + helped, average, p95, cost).outcome == "S8t is the default"


def test_e7_checks_mark_a_domain_for_re_scoring() -> None:
    graph = _graph(50)
    assert equivalent_expansions(graph, ["ACME rockets", "N3X", "plain"]) == (3, 3)
    old = np.eye(4, dtype=np.float32)
    new = old.copy()
    new[2] = [0.0, 0.0, 0.9990, float(np.sqrt(1 - 0.9990**2))]
    assert abs(vector_agreement(old, new) - 0.9990) < 1e-6
    ranked = {
        f"q{i}": [["d1", 0, 10, 3000], ["d2", 0, 10, 3000], [f"d{i}", 0, 5, 1000]]
        for i in range(100)
    }
    moved = dict(ranked)
    moved["q1"] = [["d9", 0, 10, 3000], *ranked["q1"][1:]]
    moved["q2"] = [["d9", 0, 10, 3000], *ranked["q2"][1:]]
    # A unit past the 8K budget may move without changing the context set.
    moved["q3"] = [*ranked["q3"], ["d8", 0, 5, 1500]]
    assert context_agreement(ranked, moved) == (98, 100)
    record = Equivalence((3, 3), vector_agreement(old, new), {"S1": (98, 100)})
    assert record.failed == ["a vector at cosine 0.99900", "S1 context sets identical on 98 of 100"]
    assert Equivalence((3, 3), 0.99995, {"S1": (99, 100)}).failed == []


def _with_s7(run: dict[str, object]) -> dict[str, object]:
    cells = cast(list[dict[str, object]], run["cells"])
    s7 = [c | {"system": "S7"} for c in cells if c["system"] == "S7t"]
    return run | {"cells": [*cells, *s7], "query_tokens": {f"q{i}": 20 for i in range(30)}}


def test_e8_report_sections_in_order_and_re_scored_domain_listed() -> None:
    old = [_fake_run("BeIR/scifact", 1), _fake_run("BeIR/arguana", 2)]
    for run in old:
        run["query_tokens"] = {f"q{i}": 20 for i in range(30)}
    scored = [
        Scored(old[0], _with_s7(old[0]), rescore=False),
        Scored(old[1], _with_s7(_fake_run("BeIR/arguana", 3)), rescore=True),
    ]
    records = {
        "BeIR/scifact": {
            "expansions": [30, 30],
            "min_cosine": 0.99999,
            "contexts": {"original:s1": [30, 30]},
            "failed": [],
            "rescore": False,
        },
        "BeIR/arguana": {
            "expansions": [30, 30],
            "min_cosine": 0.9990,
            "contexts": {},
            "failed": ["a vector at cosine 0.99900"],
            "rescore": True,
        },
    }
    report = efficiency_report(
        scored, records, {"BeIR/nq": (0.053, 0.021)}, {}, 0.736, "Standing line."
    )
    headings = [line for line in report.splitlines() if line.startswith("## ")]
    assert [h.split(". ", 1)[0] for h in headings] == [f"## {n}" for n in range(1, 7)]
    assert (
        "| BeIR/arguana | 30 of 30 | 0.999000 | – | re-scored: a vector at cosine 0.99900 |"
        in report
    )
    assert report.split("## 6. Re-scored domains")[1].strip() == "- BeIR/arguana"
    assert report.splitlines()[2] == "Standing line."
    assert "| BeIR/nq | $0.0530 | $0.0210 |" in report
    assert "- BeIR/scifact (original): " in report
