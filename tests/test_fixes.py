import json
import re
from collections.abc import Callable, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import cast

import httpx
import numpy as np
import pytest

from connectors.corpus.baseline import QuestionSets, baseline_cards, read_baseline
from connectors.llm.paraphrase_run import ParaphraseItem, paraphrase
from connectors.results.scale_report import review_fixes_run
from connectors.search.fixes_reference import FixesModels, TierRun, TierSuite, Variant
from connectors.search.flat_ranker import FEATURES, DocumentFacts, FlatRanker, flat_features
from connectors.search.scale_models import ProfileReranker, ProfileSettings, ScaleEncoder
from connectors.search.scale_reference import ReusedVectors, build_reusing
from core.retrieval.benchmark import IndexBuild
from core.retrieval.corpus import Document, Question, Unit
from core.retrieval.overlap import (
    REUSE_LIMIT,
    protected_terms,
    reuse,
    shared_fraction,
    shared_words,
    tercile_cuts,
    third,
)
from core.retrieval.routing import RoutingCard
from core.retrieval.scale import (
    Cohort,
    ScaleMeasurements,
    fixes_outcome,
    paired_difference,
    summarize,
)
from core.retrieval.scoring import Hit, best_passages


def test_shared_words_and_fixed_thirds() -> None:
    # E1: stop words drop out and later paraphrases are binned with the original cuts.
    question = "What GIF did Alan make for the QBR?"
    shared = shared_words(question, ["Alan posted the GIF in the QBR pack"])
    assert shared == {"gif", "alan", "qbr"}
    assert shared_fraction(question, shared) == pytest.approx(3 / 4)
    cuts = tercile_cuts([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9])
    bins = [third(value, cuts) for value in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)]
    assert [bins.count(name) for name in ("low", "mid", "high")] == [3, 3, 3]
    assert third(shared_fraction("Which animated demo was promised?", shared), cuts) == "low"
    with pytest.raises(ValueError, match="three questions"):
        tercile_cuts([0.5, 0.6])


def test_overlap_thirds_become_report_slices() -> None:
    questions = [Question(f"q{n}", "text", "basic", frozenset({"d"})) for n in range(3)]
    measured = ScaleMeasurements(
        {f"q{n}": {"recall8k": float(n % 2), "wall_ms": 1.0} for n in range(3)}
    )
    summary = summarize(measured, questions, 7, thirds={"q0": "low", "q1": "low", "q2": "high"})
    assert summary["overlap/low"]["recall8k"]["n"] == 2  # type: ignore[index]
    assert summary["overlap/high"]["recall8k"]["value"] == 0.0  # type: ignore[index]
    assert "overlap/mid" not in summary


def test_paired_difference_uses_shared_ids() -> None:
    # E7: a question missing from the paraphrased set is left out of the pairing.
    original = {f"q{n}": 1.0 for n in range(5)}
    paraphrased = {f"q{n}": 0.5 for n in range(4)}
    difference = paired_difference(paraphrased, original, 13)
    assert difference["n"] == 4
    assert difference["value"] == pytest.approx(-0.5)
    same = paired_difference(original, original, 13)
    assert same["low"] == same["high"] == 0.0


def _chat(
    reply: Callable[[str, str], str], cost: float, seen: list[dict[str, object]]
) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            endpoint = {
                "tag": "deepinfra/fp8",
                "quantization": "fp8",
                "pricing": {"prompt": "0.000001", "completion": "0.00001"},
            }
            return httpx.Response(200, json={"data": {"endpoints": [endpoint]}})
        body = json.loads(request.content)
        seen.append(body)
        text = reply(body["model"], body["messages"][1]["content"])
        return httpx.Response(
            200,
            json={
                "provider": "DeepInfra",
                "model": body["model"],
                "usage": {"cost": cost},
                "choices": [{"message": {"content": text}}],
            },
        )

    return httpx.MockTransport(handle)


_ITEMS = [
    ParaphraseItem(
        f"q{n}",
        "What GIF did Alan make for the QBR review?",
        frozenset({"gif", "alan", "qbr", "review"}),
        "A demo",
    )
    for n in range(3)
]


def _replies(check: str) -> Callable[[str, str], str]:
    def reply(model: str, _text: str) -> str:
        return (
            "Which animated demo was promised for the renewal meeting?"
            if "qwen" in model
            else check
        )

    return reply


def test_paraphrase_records_rewrite_verdict_and_cost() -> None:
    # E2: the rewriter sees the words to avoid and no document text.
    seen: list[dict[str, object]] = []
    rows: list[dict[str, object]] = []
    summary = paraphrase(
        _ITEMS, "secret-key", rows.append, 7, _chat(_replies("SAME: same need"), 0.01, seen)
    )
    rewrite_prompt = seen[0]["messages"][1]["content"]  # type: ignore[index]
    assert "Keep verbatim: Alan, GIF, QBR\nAvoid: make, review" in rewrite_prompt
    assert rewrite_prompt.count("\n") == 2
    assert seen[0]["reasoning"] == {"enabled": False}
    assert seen[1]["reasoning"] == {"enabled": True}
    assert [row["verdict"] for row in rows] == ["same"] * 3
    assert rows[0]["overlap_before"] == pytest.approx(0.8)
    assert rows[0]["overlap_after"] == 0.0
    assert rows[0]["cost_usd"] == pytest.approx(0.02)
    assert summary["spent_usd"] == pytest.approx(0.06)
    assert summary["served"] == [
        ("DeepInfra", "deepseek/deepseek-v4-flash"),
        ("DeepInfra", "qwen/qwen3.5-35b-a3b"),
    ]
    assert sorted(summary["review_ids"]) == ["q0", "q1", "q2"]  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("check", "expected"), [("DIFFERENT: drops the date", "different"), ("maybe", "unparsed")]
)
def test_rejected_or_unclear_checks_are_not_passed(check: str, expected: str) -> None:
    # E3
    rows: list[dict[str, object]] = []
    summary = paraphrase(_ITEMS[:1], "k", rows.append, 7, _chat(_replies(check), 0.01, []))
    assert rows[0]["verdict"] == expected
    assert summary["review_ids"] == []
    assert summary["verdicts"][expected] == 1  # type: ignore[index]


def test_paraphrase_stops_before_the_cap_and_keeps_the_key_out() -> None:
    # E4: the second question's rewrite would pass US$2, so it and the rest are unresolved.
    rows: list[dict[str, object]] = []
    summary = paraphrase(
        _ITEMS, "secret-key", rows.append, 7, _chat(_replies("SAME: ok"), 0.9995, [])
    )
    assert len(rows) == 1
    assert summary["unresolved"] == ["q1", "q2"]
    assert summary["stopped"]
    assert "secret-key" not in json.dumps([rows, summary])


def _units(sources: Sequence[str]) -> list[Unit]:
    return [
        Unit(n, source, 0, 5, "v1", f"note {source} {n}", f"note {source} {n}", 3)
        for n, source in enumerate(sources)
    ]


def test_best_passage_per_document() -> None:
    # E5: one unit per document, the first in rank order, at most 20 documents.
    sources = ["A", "A", "B", "C", "A", *[f"D{n}" for n in range(22)]]
    units = _units(sources)
    ranking = [Hit(n, 1 / (n + 1)) for n in range(len(units))]
    best, rest = best_passages(ranking, units, 20)
    assert [units[hit.index].source_id for hit in best][:3] == ["A", "B", "C"]
    assert len(best) == 20
    assert len({units[hit.index].source_id for hit in best}) == 20
    assert [hit.index for hit in rest][:2] == [1, 4]
    assert len(best) + len(rest) == len(ranking)


def _flat(cohort: Cohort) -> tuple[FlatRanker, list[Unit], DocumentFacts]:
    sources = [f"d{n}" for n in range(8) for _ in range(2)]
    units = _units(sources)
    cards = {
        f"d{n}": RoutingCard(
            f"d{n}", "v1", "", ("slack", "2028-10-0" + str(n + 1)) if n else ("slack",), "", ()
        )
        for n in range(8)
    }
    facts = DocumentFacts.from_cards(
        cards, {key: "slack" if int(key[1]) % 2 else "jira" for key in cards}
    )

    def lexical(query: str) -> list[Hit]:
        shift = sum(map(ord, query)) % len(units)
        order = [(n + shift) % len(units) for n in range(len(units))]
        return [Hit(index, float(len(units) - rank)) for rank, index in enumerate(order)]

    def dense(_query: str, ids: Sequence[int]) -> list[float]:
        return [1.0 if units[i].source_id in {"d1", "d4"} else 0.0 for i in ids]

    return FlatRanker(cohort, lexical, dense, units, facts, 7), units, facts


def test_flat_ranker_trains_on_exposed_labels_only() -> None:
    # E6
    exposed = [
        Question(f"e{n}", f"note question {n}", "basic", frozenset({"d1", "d4"})) for n in range(5)
    ]
    first = Cohort(exposed, [Question("h0", "note question h", "basic", frozenset({"d2"}))])
    second = Cohort(exposed, [Question("h0", "note question h", "basic", frozenset({"d7"}))])
    one, units, facts = _flat(first)
    two, _, _ = _flat(second)
    assert one.rank("note question h") == two.rank("note question h")
    assert one.examples == 5 * 16
    matrix = flat_features("note", [Hit(0, 2.0), Hit(4, 1.0)], [0.5, 0.1], units, facts)
    assert matrix.shape == (2, len(FEATURES)) == (2, 6)
    assert np.isnan(matrix[0, FEATURES.index("age_days")])
    assert matrix[1, FEATURES.index("age_days")] == 5.0


_TOPICS = ["kv cache", "quota", "billing", "latency", "gpu pool", "vpc deploy"]


def _docs() -> list[Document]:
    return [
        Document(
            f"d{n}",
            f"note {n}",
            ("slack", "jira", "gmail")[n % 3],
            f"{_TOPICS[n % 6]} update {n} " + " ".join(f"word{n}x{k}" for k in range(40)),
        )
        for n in range(12)
    ]


def _cards(docs: Sequence[Document]) -> dict[str, RoutingCard]:
    return {
        doc.id: RoutingCard(
            doc.id, doc.version, doc.title, (doc.source, "2028-10-01"), "a gist", ("Alan",)
        )
        for doc in docs
    }


def test_baseline_reuse_drops_gists(tmp_path: Path) -> None:
    # E8: tiers, cohorts and fields come from the baseline; its gists are never used.
    docs = _docs()
    (tmp_path / "results.json").write_text(
        json.dumps({"git_commit": "b8b6da9", "ambiguous_source_ids": ["dup"]})
    )
    (tmp_path / "splits.json").write_text(json.dumps({"exposed": ["e0", "e1"]}))
    (tmp_path / "tiers.json").write_text(
        json.dumps({"10M": {"tokens": 99, "source_ids": [doc.id for doc in docs]}})
    )
    (tmp_path / "routing-cards.jsonl").write_text(
        "".join(json.dumps(asdict(card)) + "\n" for card in _cards(docs).values())
    )
    baseline = read_baseline(tmp_path)
    assert (baseline.commit, baseline.exposed, baseline.ambiguous) == (
        "b8b6da9",
        ["e0", "e1"],
        {"dup"},
    )
    assert baseline.tiers["10M"] == [doc.id for doc in docs]
    cards = baseline_cards(baseline)
    assert all(card.gist == "" for card in cards.values())
    assert "a gist" not in cards["d0"].text({}, include_gist=True)


class _Encoder:
    width = 16
    cap = 272

    def cut(self, items: Sequence[str]) -> int:
        return 0

    def embed(self, items: Sequence[str], query: bool = False) -> np.ndarray:
        out = np.zeros((len(items), self.width), dtype=np.float32)
        for row, text in enumerate(items):
            for word in text.lower().split():
                out[row, sum(map(ord, word)) % self.width] += 1.0
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


class _Reranker:
    def score(
        self,
        query: str,
        candidates: Sequence[Hit],
        units: Sequence[Unit],
        settings: ProfileSettings,
    ) -> tuple[list[Hit], dict[str, float]]:
        return list(reversed(candidates[:50])) + list(candidates[50:]), {}


def _run(tmp_path: Path) -> tuple[TierRun, FixesModels]:
    docs = _docs()
    suite = TierSuite(
        "10M",
        1000,
        docs,
        _cards(docs),
        lambda text: [(m.start(), m.end()) for m in re.finditer(r"\S+", text)],
        tmp_path / "10M",
        {},
    )
    exposed = [
        Question(f"e{n}", f"{_TOPICS[n % 6]} update", "basic", frozenset({f"d{n}"}))
        for n in range(6)
    ]
    original = [
        Question(f"h{n}", f"{_TOPICS[n % 6]} news", "basic", frozenset({f"d{n + 6}"}))
        for n in range(6)
    ]
    paraphrased = [
        Question(q.id, q.text.replace("news", "change"), q.category, q.gold) for q in original[:5]
    ]
    thirds = {
        "original": {q.id: "low" for q in original},
        "paraphrased": {q.id: "mid" for q in paraphrased},
    }
    models = FixesModels(
        cast("ScaleEncoder", _Encoder()),
        cast("ScaleEncoder", _Encoder()),
        cast("ProfileReranker", _Reranker()),
        ProfileSettings(cap=128),
        lambda cap: cast("ScaleEncoder", _Encoder()),
    )
    return TierRun(suite, QuestionSets(exposed, original, paraphrased, thirds)), models


def test_failed_variant_is_a_failed_cell(tmp_path: Path) -> None:
    # E9
    tier, _ = _run(tmp_path)

    def broken() -> Variant:
        raise ValueError("index build ran out of disk")

    rows = list(tier.attempt("dense / qwen3-0.6b", broken))
    assert [row["question_set"] for row in rows] == ["original", "paraphrased"]
    assert rows[0]["failed"] == "ValueError: index build ran out of disk"
    ok = list(
        tier.attempt("BM25", lambda: Variant("BM25", tier.suite.lexical.rank, IndexBuild(0, 0, 0)))
    )
    status, detail = fixes_outcome(ok + rows)
    assert status == "incomplete" and "dense / qwen3-0.6b" in detail


def test_every_variant_cites_and_respects_access_on_both_sets(tmp_path: Path) -> None:
    # E10: the full tier suite on a fixture, with fake encoders and reranker.
    tier, models = _run(tmp_path)
    rules: dict[str, object] = {}
    rows = list(tier.rows(models, rules))
    assert not [row for row in rows if "failed" in row], [row.get("failed") for row in rows]
    variants = {row["variant"] for row in rows}
    assert {
        "BM25",
        "dense / qwen3-0.6b",
        "flat LambdaMART over BM25 top-100",
        "routing cards, fields only / LambdaMART",
    } <= variants
    assert any(name.startswith("rerank best passage top-20") for name in variants)
    for row in rows:
        audit = cast("dict[str, int]", row["audit"])
        assert audit["invalid_citations"] == audit["unauthorized_units"] == 0
        assert audit["unique_unit_citations_checked"] > 0
    paraphrased = [row for row in rows if row["question_set"] == "paraphrased"]
    assert all(row["paraphrase_minus_original"]["recall8k"]["n"] == 5 for row in paraphrased)  # type: ignore[index]
    assert "overlap/low" in rows[0]["slices"]  # type: ignore[operator]
    assert rules["10M"]["kept"] in {True, False}  # type: ignore[index]
    assert rules["10M flat training examples"] > 0  # type: ignore[operator]


def test_nested_tier_reuses_passage_vectors(tmp_path: Path) -> None:
    # The 20M index embeds only passages absent from 10M and carries the 10M build cost.
    seen: list[str] = []

    class Counting(_Encoder):
        def embed(self, items: Sequence[str], query: bool = False) -> np.ndarray:
            seen.extend(items)
            return super().embed(items, query)

    encoder = cast("ScaleEncoder", Counting())
    small, large = _units(["a", "b"]), _units(["a", "b", "c"])
    reused = ReusedVectors()
    first, first_build = build_reusing(small, encoder, tmp_path / "s.npy", reused)
    second, second_build = build_reusing(large, encoder, tmp_path / "l.npy", reused)
    assert seen == [unit.index_text for unit in small] + [large[2].index_text]
    assert np.array_equal(second[:2], first)
    assert np.array_equal(second[2], _Encoder().embed([large[2].index_text])[0])
    assert second_build.cpu >= first_build.cpu


_REVIEWED = {
    # Hemanth's too-close rejects and two of his accepts (runs/paraphrase-eba0d18).
    "qst_0479": (
        "What triggers Redwood's expansion from PLG-led adoption to sales-assisted enterprise "
        "for Dedicated and Private?",
        "What prompts Redwood to shift from PLG-driven adoption to sales-supported enterprise "
        "models for Dedicated and Private?",
    ),
    "qst_0226": (
        "During the 10:00 UTC partial rollout that caused structured function-invocation outputs "
        "to sometimes drop or swap argument fields, what small hotfix was added in the "
        "batching/serving path to prevent argument-buffer interleaving?",
        "During the 10:00 UTC partial deployment that led to structured function-invocation "
        "outputs occasionally dropping or swapping argument fields, what minor patch was "
        "introduced in the batching and serving pipeline to stop argument-buffer mixing?",
    ),
    "qst_0220": (
        "In our GPU inference runtime, what configuration change was shown to eliminate out of "
        "memory crashes caused by combining lookahead cache allocation with aggressive request "
        "coalescing on long context runs, even though it slightly increased tail latency?",
        "In our GPU inference runtime, what setting adjustment was demonstrated to prevent "
        "memory exhaustion errors resulting from pairing lookahead cache setup with aggressive "
        "request merging during extended context processing, despite causing a minor rise in "
        "tail delay?",
    ),
    "qst_0429": (
        "Do I need to set enable_tool_signal for tool-signal in the Responses v9 OpenAI-compat "
        "streaming bridge?",
        "Is configuring the tool-signal flag required within the v9 OpenAI-compatible streaming "
        "interface for Responses?",
    ),
    "qst_0048": (
        "What are the initial weighting percentages for the signals used in the Model "
        "Resilience Propensity Index, before the 4-week recalibration?",
        "What are the starting percentage values assigned to the indicators within the Model "
        "Resilience Propensity framework prior to the 4-week adjustment?",
    ),
}


def test_too_close_rewrites_are_rejected_without_a_check() -> None:
    # E13: the reuse rule matches Hemanth's too-close decisions, and names are kept.
    assert [qid for qid, (o, r) in _REVIEWED.items() if reuse(o, r) >= REUSE_LIMIT] == [
        "qst_0479",
        "qst_0226",
        "qst_0220",
    ]
    assert {"Responses", "v3", "mini-bundle"} <= protected_terms(
        "In the OpenAI Responses v3 work and the mini-bundle API, what changed?"
    )
    original, rewrite = _REVIEWED["qst_0479"]
    item = ParaphraseItem(
        "qst_0479", original, frozenset({"redwood", "adoption", "enterprise"}), ""
    )
    seen: list[dict[str, object]] = []
    rows: list[dict[str, object]] = []
    paraphrase([item], "k", rows.append, 7, _chat(lambda _m, _t: rewrite, 0.01, seen))
    assert (rows[0]["verdict"], rows[0]["attempts"]) == ("too_close", 3)
    assert len(seen) == 3
    assert "Rejected rewrite: " in seen[1]["messages"][1]["content"]  # type: ignore[index]
    prompt = seen[0]["messages"][1]["content"]  # type: ignore[index]
    assert "Keep verbatim: Dedicated, PLG-led, Private, Redwood, sales-assisted" in prompt
    assert prompt.endswith("Avoid: adoption, enterprise, expansion, triggers")


def test_dense_probes_report_size_prefix_and_cap(tmp_path: Path) -> None:
    # E12: four probes on the original questions only, each passage read in full.
    tier, models = _run(tmp_path)
    rows = [row for row in tier.rows(models, {}) if "probe" in row]
    assert [(row["probe"]["passage_tokens"], row["probe"]["prefix"]) for row in rows] == [  # type: ignore[index]
        (128, "title + source"),
        (256, "title + source"),
        (384, "title + source"),
        (256, "title only, uncut"),
    ]
    assert {row["question_set"] for row in rows} == {"original"}
    assert all(row["probe"]["passages_cut"] == 0 for row in rows)  # type: ignore[index]
    assert all("delta_recall8k" in row["metrics"] for row in rows)  # type: ignore[operator]


def test_review_splits_paraphrased_results_into_accepted_and_unreviewed(tmp_path: Path) -> None:
    # E14: accepted q1-q3, rejected q4, unreviewed q5-q6; measurements are not changed.
    def row(question_set: str, variant: str, value: float) -> dict[str, object]:
        ids = [f"q{n}" for n in range(1, 7)]
        return {
            "cohort": f"10M / {question_set}",
            "tier": "10M",
            "question_set": question_set,
            "variant": variant,
            "metrics": {},
            "per_query": {qid: {"recall8k": value, "ndcg10": value / 2} for qid in ids},
        }

    rows = [
        row("original", "BM25", 1.0),
        row("paraphrased", "BM25", 0.5),
        row("original", "hybrid", 1.0),
        row("paraphrased", "hybrid", 0.75),
    ]
    run = tmp_path / "fixes"
    run.mkdir()
    payload = {"phase": "fixes", "status": "done", "git_commit": "abc", "stages": {}}
    (run / "results.json").write_text(json.dumps(payload | {"comparisons": rows}))
    decisions = tmp_path / "decisions.jsonl"
    decisions.write_text(
        "".join(
            json.dumps({"id": qid, "decision": verdict}) + "\n"
            for qid, verdict in (
                ("q1", "accept"),
                ("q2", "accept"),
                ("q3", "accept"),
                ("q4", "reject"),
            )
        )
    )
    review_fixes_run(run, decisions, tmp_path / "out", 7)
    result = json.loads((tmp_path / "out" / "results.json").read_text())
    assert result["comparisons"] == rows
    subsets = {(s["variant"], s["subset"]): s for s in result["reviewed_paraphrases"]["subsets"]}
    hybrid = subsets[("hybrid", "accepted")]
    assert (hybrid["n"], subsets[("hybrid", "unreviewed")]["n"]) == (3, 2)
    assert hybrid["recall8k"]["value"] == pytest.approx(0.75)
    assert hybrid["minus_original"]["recall8k"]["value"] == pytest.approx(-0.25)
    assert hybrid["minus_bm25"]["ndcg10"]["value"] == pytest.approx(0.125)
    report = (tmp_path / "out" / "report.md").read_text()
    assert "## Paraphrases accepted in review" in report and "### Unreviewed" in report
    with pytest.raises(ValueError, match="accept or reject"):
        decisions.write_text(json.dumps({"id": "q1", "decision": "maybe"}) + "\n")
        review_fixes_run(run, decisions, tmp_path / "again", 7)
