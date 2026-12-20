"""Spec 005 evals (specs/005-cross-domain-confirmation/evals.md)."""

import bz2
import csv
import hashlib
import json
import re
from collections.abc import Callable, Sequence
from hashlib import sha256
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import httpx
import numpy as np
import pytest

from config.confirmation import PERSONAS
from config.domains import REGISTER, DomainSource
from connectors.corpus import alias_ratings, domain_sources, edgar, grading
from connectors.corpus.company_domains import accepted_rewrites
from connectors.corpus.domain_sources import kept_passages, sampled
from connectors.corpus.sheets import (
    accepted,
    paraphrase_sample,
    review_sheet,
    write_sheet,
)
from connectors.corpus.web_text import html_blocks
from connectors.corpus.wikinews import read_dump
from connectors.llm import claude_code
from connectors.llm.claude_code import Session
from connectors.results import freeze
from connectors.results.confirmation_report import (
    SECTIONS,
    confirmation_report,
    fallback_warnings,
)
from connectors.results.environment import run_environment
from connectors.results.freeze import refusals, settings
from connectors.results.overnight_report import overnight_report
from connectors.search.domain_runner import run_domain
from connectors.search.scale_models import ScaleEncoder
from core.retrieval.alias_gate import DomainPrecision, Precision
from core.retrieval.aliases import AliasGraph, alias_graph
from core.retrieval.confirmation import Comparison, compare, decide, domain_average, holm, latency
from core.retrieval.context import no_frame, title_frame
from core.retrieval.corpus import Block, Document, Unit, table_units, unitize
from core.retrieval.domain_scoring import DomainQuestion, Gold, scored
from core.retrieval.product_brief import Evidence, PackageQuestion
from tests.test_fixes import _Encoder


def _no_network(*args: object, **kwargs: object) -> None:
    raise AssertionError("the loader reached the network")


@pytest.mark.parametrize(
    "name",
    ["not-registered/dataset", "BeIR/fiqa", "yixuantt/MultiHopRAG", "unpinned/dataset"],
)
def test_e12_uncleared_sources_are_refused_before_any_request(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Unregistered, excluded, pending legal, and usable but not yet pinned.
    unpinned = DomainSource("unpinned/dataset", "news", "CC BY", "usable", "https://example.org")
    monkeypatch.setattr(domain_sources, "REGISTER", (*REGISTER, unpinned))
    monkeypatch.setattr(httpx, "stream", _no_network)
    with pytest.raises(ValueError, match=name.replace("/", ".")):
        domain_sources.fetch_source(name, "corpus.jsonl.gz", tmp_path)


def test_e12_register_lists_every_verdict() -> None:
    verdicts = {source.verdict for source in REGISTER}
    assert verdicts == {"usable", "dropped", "excluded", "pending"}
    # A public dataset cites the page stating its licence; in-house data cites its own README.
    assert all(
        source.evidence.startswith("https://") or Path(source.evidence).is_file()
        for source in REGISTER
    )


def _offsets(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]


def test_e1_an_empty_title_field_adds_no_prefix_and_no_id() -> None:
    passage = Document("4983", "", "beir", "Vitamin D lowers the risk of fractures.")
    for frame in (title_frame, no_frame):
        (unit,) = unitize([passage], _offsets, frame=frame)
        assert unit.index_text == passage.text
        assert "4983" not in unit.index_text


def test_e3_s1_indexes_text_alone_and_s1t_adds_the_title() -> None:
    page = Document("p1", "Bone health", "beir", "Vitamin D lowers the risk of fractures.")
    (plain,) = unitize([page], _offsets, frame=no_frame)
    (titled,) = unitize([page], _offsets, frame=title_frame)
    assert plain.index_text == plain.evidence == page.text
    assert titled.index_text == f"Bone health\n{page.text}"


def _filing(long_words: int = 600) -> str:
    long = " ".join(f"word{i}" for i in range(long_words))
    return (
        "<html><head><title>10-K</title><script>var x = 1;</script></head><body>"
        '<div style="display:none"><ix:header><ix:hidden>hidden fact</ix:hidden></ix:header></div>'
        "<h1>Item 7. Management's Discussion</h1>"
        "<p>Revenue rose in 2025.</p><p>Costs fell.</p><div>Margins <b>improved</b>.</div>"
        "<table><tr><td>Year</td><td></td><td>Revenue</td></tr>"
        "<tr><td>2025</td><td></td><td><ix:nonFraction>1,200</ix:nonFraction></td></tr>"
        "<tr><td>2024</td><td></td><td>1,000</td></tr></table>"
        f"<p>{long}</p></body></html>"
    )


def test_e8_units_follow_paragraphs_and_rows_and_cap_long_paragraphs() -> None:
    blocks = html_blocks(_filing())
    document = Document("f1", "", "edgar", "\n\n".join(block.text for block in blocks))
    units = table_units([document], {"f1": blocks}, _offsets, frame=no_frame)
    rows = [unit for unit in units if "2025 | 1,200" in unit.evidence]
    assert len(rows) == 1
    assert rows[0].index_text == "Year | Revenue\n2025 | 1,200"
    assert all(unit.tokens <= 256 for unit in units)
    long_units = [unit for unit in units if "word" in unit.evidence]
    assert len(long_units) == 3
    assert any(
        unit.evidence.startswith("Item 7.") and "Margins improved." in unit.evidence
        for unit in units
    )


def test_e13_hostile_html_keeps_text_and_tables_and_drops_scripts_and_hidden_facts() -> None:
    nested = "<table><tr><td>Outer<table><tr><td>Inner</td></tr></table></td></tr></table>"
    page = _filing(long_words=200_000) + nested + "<p>unclosed <b>bold"
    blocks = html_blocks(page)
    text = "\n".join(block.text for block in blocks)
    assert "var x" not in text and "hidden fact" not in text and "10-K" not in text
    assert "Inner" in text and "Outer" in text and "unclosed bold" in text
    headed = [block for block in blocks if block.outline]
    assert headed[0].outline == ((0, 31, 1, "Item 7. Management's Discussion"),)


_PATTERNS = (
    "In March the Federal Reserve (Fed) held rates. "
    "The Aster 7 Pro Max (codename K3) ships in May. "
    "Brightline Rail, formerly known as Florida East Coast Industries, expanded. "
    "Apple Inc. (NASDAQ: AAPL) reported results. "
    "Chairman Jerome Powell spoke on Monday. Powell added that inflation eased. "
    'Halden Mobile ("Halden") supplies the radios.'
)
_CONTRACT = (
    'This Agreement is between {name} (the "Company") and its supplier. The Company shall pay.'
)


def _graph() -> AliasGraph:
    return alias_graph(
        [
            Document("news", "", "test", _PATTERNS),
            Document("c1", "", "test", _CONTRACT.format(name="XYZ Holdings, Inc.")),
            Document("c2", "", "test", _CONTRACT.format(name="Acme Widgets LLC")),
            Document(
                "smiths",
                "",
                "test",
                "Mr. John Smith said sales rose. Ms. Jane Smith disagreed. Smith left.",
            ),
        ]
    )


def test_e2_each_alias_pattern_with_kind_span_and_scope() -> None:
    graph = _graph()
    found = {(a.alias, a.name, a.kind, a.scope) for a in graph.aliases}
    assert {
        ("Fed", "Federal Reserve", "short form", "global"),
        ("K3", "Aster 7 Pro Max", "codename", "global"),
        ("Florida East Coast Industries", "Brightline Rail", "also known as", "global"),
        ("AAPL", "Apple Inc.", "ticker", "global"),
        ("Powell", "Jerome Powell", "person", "local"),
        ("Halden", "Halden Mobile", "short form", "global"),
        ("Company", "XYZ Holdings, Inc.", "definition", "local"),
        ("Company", "Acme Widgets LLC", "definition", "local"),
    } <= found
    for item in graph.aliases:
        text = {"news": _PATTERNS}.get(item.document)
        if text is not None:
            # The span states the alias: the alias itself, or the full name a surname is cut from.
            assert item.alias in text[item.start : item.end]
    assert "fed" in graph.expand("What did the Fed decide?").lower()
    assert "Federal Reserve" in graph.expand("What did the Fed decide?")
    assert "AAPL" in graph.expand("Apple Inc. revenue")


def test_e2_local_aliases_stay_in_their_document_and_shared_surnames_are_dropped() -> None:
    graph = _graph()
    assert graph.local_names("c1", "The Company shall pay.") == ["XYZ Holdings, Inc."]
    assert graph.local_names("c2", "The Company shall pay.") == ["Acme Widgets LLC"]
    assert graph.local_names("news", "The Company shall pay.") == []
    assert graph.local_names("smiths", "Smith left.") == []
    assert "smith" in graph.ambiguous
    assert graph.expand("the Company") == "the Company"


def test_e14_lineage_and_ambiguous_names_are_never_expanded() -> None:
    graph = alias_graph(
        [
            Document("a", "", "test", "Aster 6 (predecessor of Aster 7) sold well."),
            Document("b", "", "test", 'Aster 7 Pro Phone ("Pro") ships.'),
            Document("c", "", "test", 'Aster 6 Pro Phone ("Pro") shipped.'),
        ]
    )
    assert [(item.alias, item.name) for item in graph.lineage] == [("Aster 7", "Aster 6")]
    assert graph.expand("Aster 6 battery") == "Aster 6 battery"
    assert "pro" in graph.ambiguous
    assert graph.expand("Pro battery") == "Pro battery"


def test_e2_an_acronym_takes_the_shortest_name_it_fits() -> None:
    graph = alias_graph(
        [Document("d", "", "test", "In 2024 International Monetary Fund (IMF) staff met.")]
    )
    assert [(a.alias, a.name) for a in graph.aliases] == [("IMF", "International Monetary Fund")]


def _row(
    domain: str,
    value: float,
    low: float,
    high: float,
    system: str = "S8t",
    against: str = "S1",
    p: float = 0.01,
) -> Comparison:
    return Comparison(domain, "original", system, against, value, low, high, p, 10, 2)


def test_e4_one_clear_loss_names_the_domain_whatever_the_average() -> None:
    rows = [_row(f"d{i}", 5, 2, 8) for i in range(5)] + [_row("legal", -4, -7, -1)]
    rows += [_row(f"d{i}", 2, 1, 3, against="S7t") for i in range(6)]
    decision = decide(
        rows, {"S8t": (5.0, 3.0, 7.0), "S7t": (4.0, 2.0, 6.0)}, {"S8t": 250, "S7t": 240}, 0.023
    )
    assert decision.outcome == "generic fix and rerun needed: legal"


def test_e4_without_losses_the_rule_picks_s8t_or_s7t() -> None:
    rows = [_row(f"d{i}", 5, 2, 8) for i in range(6)]
    alias = [_row(f"d{i}", 1, -1, 3, against="S7t", p=0.2) for i in range(6)]
    limits = ({"S8t": (5.0, 3.0, 7.0), "S7t": (4.0, 2.0, 6.0)}, {"S8t": 250.0, "S7t": 240.0}, 0.023)
    helped = alias[:5] + [_row("d5", 3, 1, 5, against="S7t", p=0.001)]
    assert decide(rows + helped, *limits).outcome == "S8t is the default"
    assert (
        decide(rows + alias, *limits).outcome
        == "S7t is the default, with the alias graph as an option"
    )
    slow = ({"S8t": (5.0, 3.0, 7.0), "S7t": (4.0, -1.0, 6.0)}, {"S8t": 350.0, "S7t": 240.0}, 0.023)
    assert decide(rows + helped, *slow).outcome == "no default change: BM25 stays"


def test_e15_warnings_and_holm() -> None:
    warned = _row("news", -3, -6, 1)
    assert warned.warning and not warned.clear_loss
    wins = [
        _row(f"d{i}", 5, 1, 9, p=p) for i, p in enumerate([0.001, 0.004, 0.009, 0.0125, 0.03, 0.04])
    ]
    # Holm at 0.05 over 6: 0.001<=0.05/6, 0.004<=0.05/5, 0.009<=0.05/4, 0.0125<=0.05/3,
    # then 0.03>0.05/2 stops.
    assert [item.domain for item in holm(wins)] == ["d0", "d1", "d2", "d3"]
    assert decide(
        [warned, *wins],
        {"S8t": (5.0, 3.0, 7.0), "S7t": (4.0, 2.0, 6.0)},
        {"S8t": 250.0, "S7t": 240.0},
        0.023,
    ).warnings == (warned,)


def test_e15_paired_bootstrap_and_domain_average() -> None:
    system = {f"q{i}": 1.0 for i in range(40)}
    baseline = {f"q{i}": (0.0 if i < 10 else 1.0) for i in range(40)}
    row = compare(("d", "original", "S8t", "S1"), system, baseline, seed=1, resamples=2000)
    assert row.value == pytest.approx(25.0)
    assert 10 < row.low < 25 < row.high <= 40
    assert (row.improved, row.worsened, row.p) == (10, 0, 0.0)
    value, low, high = domain_average(
        {"a": {"q": 0.1, "r": 0.1}, "b": {"q": 0.3, "r": 0.3}}, 1, 500
    )
    assert (value, low, high) == pytest.approx((20.0, 20.0, 20.0))


class _DomainEncoder(_Encoder):
    def tokens(self, text: str) -> int:
        return len(text.split())

    def cut(self, items: Sequence[str]) -> int:
        return 0


class _CountingEncoder(_DomainEncoder):
    def __init__(self) -> None:
        self.documents: list[str] = []

    def embed(self, items: Sequence[str], query: bool = False) -> np.ndarray:
        if not query:
            self.documents += items
        return super().embed(items, query)


def _unit(source: str, tokens: int, start: int = 0) -> Unit:
    return Unit(0, source, start, start + 10, "v", "text", "text", tokens)


def test_e7_crowding_diagnostics() -> None:
    question = DomainQuestion("q", "query", (Gold("b"),))
    ranked = [_unit("a", 5000), _unit("b", 2000), _unit("c", 1000), _unit("d", 900)]
    assert scored(question, ranked, 8000) == {
        "recall": 1.0,
        "distinct_files": 3.0,
        "top_file_share": 0.625,
    }
    spans = DomainQuestion("q", "query", (Gold("a", 100, 120), Gold("a", 5, 8)))
    assert scored(spans, [_unit("a", 10)], 8000)["recall"] == 0.5


def test_e9_samples_are_seeded() -> None:
    questions = [DomainQuestion(f"q{i:04d}", "x", (Gold("d"),)) for i in range(1200)]
    first, second = sampled(questions), sampled(list(reversed(questions)))
    assert len(first) == 500 and first == second


def _fixture_beir(folder: Path) -> dict[str, Path]:
    import pyarrow as pa
    import pyarrow.parquet as pq

    corpus = folder / "corpus.parquet"
    pq.write_table(
        pa.table(
            {
                "_id": ["p1", "p2", "q3"],
                "title": ["Bone health", "", "Arguments"],
                "text": [
                    "Vitamin D lowers fracture risk.",
                    "Calcium intake.",
                    "Q3 is itself a document.",
                ],
            }
        ),
        corpus,
    )
    queries = folder / "queries.parquet"
    pq.write_table(
        pa.table({"_id": ["q1", "q2", "q3"], "text": ["vitamin d", "zinc", "q3 text"]}), queries
    )
    qrels = folder / "test.tsv"
    qrels.write_text(
        "query-id\tcorpus-id\tscore\nq1\tp1\t1\nq2\tmissing\t1\nq3\tp2\t1\nq1\tp2\t0\n"
    )
    return {
        "corpus/corpus-00000-of-00001.parquet": corpus,
        "queries/queries-00000-of-00001.parquet": queries,
        "test.tsv": qrels,
    }


def test_e16_missing_evidence_is_excluded_with_its_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _fixture_beir(tmp_path)
    monkeypatch.setattr(domain_sources, "fetch_source", lambda name, asset, cache: files[asset])
    domain = domain_sources.beir("BeIR/scifact", tmp_path)
    assert [q.id for q in domain.questions] == ["q1", "q3"]
    assert domain.excluded == {"q2": "evidence missing"}
    assert domain.questions[0].gold == (Gold("p1"),)
    assert domain.questions[1].own_document == "q3"
    assert [doc.title for doc in domain.documents] == ["Bone health", "", "Arguments"]


def test_e17_vectors_are_reused_only_for_unchanged_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _fixture_beir(tmp_path)
    monkeypatch.setattr(domain_sources, "fetch_source", lambda name, asset, cache: files[asset])
    domain = domain_sources.beir("BeIR/scifact", tmp_path)
    first = _CountingEncoder()
    result = run_domain(domain, cast(ScaleEncoder, first), _offsets, tmp_path / "gpu")
    assert {cell["system"] for cell in result["cells"]} == {
        "S1",
        "S1t",
        "S7",
        "S7t",
        "S8",
        "S8t",
        "C1",
    }
    assert first.documents
    reuse = _CountingEncoder()
    run_domain(domain, cast(ScaleEncoder, reuse), _offsets, tmp_path / "cpu", tmp_path / "gpu")
    assert reuse.documents == []
    domain.documents[0] = Document(
        "p1", "Bone health", "beir", "Vitamin D lowers hip fracture risk."
    )
    domain.blocks["p1"] = [Block("Vitamin D lowers hip fracture risk.")]
    changed = _CountingEncoder()
    run_domain(domain, cast(ScaleEncoder, changed), _offsets, tmp_path / "cpu2", tmp_path / "gpu")
    # Embedded once for S7t (S8t's unit has the same text and reuses it) and once for S8.
    assert changed.documents == [
        "Bone health\nVitamin D lowers hip fracture risk.",
        "Vitamin D lowers hip fracture risk.",
    ]


def test_e5_a_changed_setting_or_code_file_is_refused_unless_a_crash_fix() -> None:
    frozen = {"settings": settings(), "question_files": {"q.jsonl": "abc"}, "crash_fixes": []}
    assert refusals(frozen, settings(), {"q.jsonl": "abc"}, []) == []
    changed = settings() | {"PRIMARY_BUDGET": 9000}
    assert refusals(frozen, changed, {"q.jsonl": "abc"}, []) == [
        "setting PRIMARY_BUDGET is 9000, frozen 8000"
    ]
    assert refusals(frozen, settings(), {"q.jsonl": "xyz"}, []) == ["question file q.jsonl changed"]
    code = ["connectors/search/domain_runner.py"]
    assert refusals(frozen, settings(), {"q.jsonl": "abc"}, code) == [
        "code file connectors/search/domain_runner.py changed after the freeze"
    ]
    fixed = frozen | {"crash_fixes": [{"commit": "c0ffee", "files": code, "reason": "crash"}]}
    assert refusals(fixed, settings(), {"q.jsonl": "abc"}, code) == []


def test_e6_the_pool_is_deduplicated_shuffled_anonymous_and_judged_in_one_session() -> None:
    docs = {name: Document(name, f"Title {name}", "t", "x" * 200) for name in "abcde"}
    unit = {name: Unit(0, name, 0, 10, docs[name].version, "x", "x", 5) for name in "abcde"}
    question = DomainQuestion("q1", "what is k3?", (Gold("a"),))
    systems = [[unit["a"], unit["b"]], [unit["b"], unit["c"]]]
    found = grading.pool(question, systems, [unit["d"], unit["a"]], [unit["e"]], docs)
    assert sorted(c.document for c in found) == ["a", "b", "c", "d", "e"]
    reordered = grading.pool(
        question, list(reversed(systems)), [unit["a"], unit["d"]], [unit["e"]], docs
    )
    assert found == reordered  # the order says nothing about which system found a unit
    sessions: list[str] = []

    def grader(prompt: str, name: str) -> Session:
        sessions.append(prompt)
        lines = [line for line in prompt.splitlines() if line.startswith("[")]
        assert all(
            re.fullmatch(r"\[\d\] Title: Title [a-e] \| Location: [a-e], characters 0-10", ln)
            for ln in lines
        )
        reply = [
            {"passage": n, "label": "relevant" if n == 1 else "not relevant", "reason": "r"}
            for n in range(1, 6)
        ]
        return Session(name, json.dumps(reply), Path("unused"))

    judged = grading.judge(question, found, grader)
    assert len(sessions) == 1 and "S1" not in sessions[0]
    assert [v["label"] for v in judged.values()].count("relevant") == 1


def test_e6_persona_sessions_see_only_the_description_and_titles(tmp_path: Path) -> None:
    docs = {f"d{i}": Document(f"d{i}", f"Filing {i}", "t", f"SECRET BODY {i}") for i in range(300)}
    titles = grading.title_sample(docs)
    assert len(titles) == 200 and titles == grading.title_sample(dict(reversed(docs.items())))
    prompts: list[str] = []

    def grader(prompt: str, name: str) -> Session:
        prompts.append(prompt)
        count = int(re.search(r"Write (\d+) questions", prompt).group(1))  # type: ignore[union-attr]  # the prompt always states it
        reply = [{"task": "t", "question": f"{name} {n}"} for n in range(count)]
        return Session(name, json.dumps(reply), tmp_path / f"{name}.json")

    out = grading.write_questions(
        "finance", "Annual reports.", titles, 40, grader, tmp_path / "q.jsonl"
    )
    assert len(prompts) == 3 and not any("SECRET" in p for p in prompts)
    lines = out.read_text().splitlines()
    assert grading.persona_split(40) == [14, 13, 13]
    assert len(lines) == 40 and {json.loads(line)["persona"] for line in lines} == set(PERSONAS)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    assert out.with_suffix(".sha256").read_text().strip() == digest
    grading.write_questions("finance", "Changed.", titles, 40, grader, out)
    assert len(prompts) == 3  # frozen: never rewritten


def test_e10_only_accepted_paraphrases_count(tmp_path: Path) -> None:
    questions = [DomainQuestion(f"q{i}", f"question {i}", (Gold("d"),)) for i in range(60)]
    sample = paraphrase_sample(questions)
    assert len(sample) == 40 and sample == paraphrase_sample(list(reversed(questions)))
    sheet = tmp_path / "review.csv"
    review_sheet(sheet, [(q, f"reworded {q.id}") for q in sample])
    rows = list(csv.reader(sheet.read_text().splitlines()))
    for row in rows[1:]:
        row[3] = "reject" if row[0] in {sample[0].id, sample[1].id, sample[2].id} else "Accept"
    with sheet.open("w", newline="") as out:
        csv.writer(out).writerows(rows)
    kept = accepted(sheet)
    assert len(kept) == 37 and sample[0].id not in kept


def test_e10_opus_paraphrase_reviews_stand_at_14_of_15(tmp_path: Path) -> None:
    questions = [DomainQuestion(f"q{i}", f"question {i}", (Gold("d"),)) for i in range(40)]
    sheet = tmp_path / "review.csv"
    review_sheet(sheet, [(q, f"reworded {q.id}") for q in questions])

    def grader(prompt: str, name: str) -> Session:
        reply = [{"row": n, "decision": "reject" if n <= 3 else "accept"} for n in range(1, 41)]
        return Session(name, json.dumps(reply), Path("unused"))

    opus = grading.review_with_opus(sheet, grader, "review-scifact")
    check = grading.review_check_sheet(sheet)
    rows = list(csv.DictReader(check.read_text().splitlines()))
    assert len(rows) == 15 and all(r["decision (accept or reject)"] == "" for r in rows)
    decided = {
        r["question_id"]: r["decision (accept or reject)"]
        for r in csv.DictReader(opus.read_text().splitlines())
    }
    flip = rows[0]["question_id"]
    for r in rows:
        same = decided[r["question_id"]]
        r["decision (accept or reject)"] = (
            {"accept": "reject", "reject": "accept"}[same] if r["question_id"] == flip else same
        )
    write_sheet(check, list(rows[0]), [list(r.values()) for r in rows])
    standing, who = grading.reviewed(sheet)
    assert who == "Opus (agreement 14 of 15)" and len(accepted(standing)) == 37


def _fake_run(domain: str, seed: int) -> dict[str, object]:
    rng = np.random.default_rng(seed)
    cells = []
    for system, lift in (
        ("S1", 0.0),
        ("S1t", 0.02),
        ("S7t", 0.1),
        ("S8", 0.12),
        ("S8t", 0.12),
        ("C1", -0.05),
    ):
        for budget in (2000, 8000):
            per = {
                f"q{i}": {
                    "recall": float(min(1.0, max(0.0, 0.5 + lift + rng.normal(0, 0.1)))),
                    "distinct_files": 10.0,
                    "top_file_share": 0.2,
                }
                for i in range(30)
            }
            cells.append(
                {
                    "system": system,
                    "budget": budget,
                    "per_question": per,
                    "p50_ms": 50.0,
                    "p95_ms": 120.0,
                    "ms_per_question": {q: 100.0 if i % 2 else 1500.0 for i, q in enumerate(per)},
                    "units": 100,
                    "citations_checked": 40,
                    "citations_invalid": 0,
                }
            )
    return {
        "domain": domain,
        "documents": 100,
        "questions": 30,
        "excluded": {},
        "parse_failures": {},
        "aliases": {"ticker": 2},
        "ambiguous_aliases": 0,
        "lineage_links": 0,
        "index_costs": {"s7t_seconds": 10.0, "s7t_tokens": 1e6},
        "cells": cells,
        "device": "cuda",
        "frozen": False,
        "query_tokens": {f"q{i}": 20 if i % 2 else 200 for i in range(30)},
        "queries_cut": 0,
    }


def test_e11_report_sections_in_order() -> None:
    report = confirmation_report(
        [_fake_run("BeIR/scifact", 1), _fake_run("BeIR/arguana", 2)], 0.736
    )
    positions = [report.index(title) for title in SECTIONS]
    assert positions == sorted(positions)
    assert "Dry run" in report and "Carried: Aster 7 v2.1" in report
    assert "| BeIR/scifact | S8t |" in report


def test_e18_e19_citations_resolve_and_no_key_reaches_run_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _fixture_beir(tmp_path)
    monkeypatch.setattr(domain_sources, "fetch_source", lambda name, asset, cache: files[asset])
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret-value")
    domain = domain_sources.beir("BeIR/scifact", tmp_path)
    result = run_domain(domain, cast(ScaleEncoder, _DomainEncoder()), _offsets, tmp_path / "run")
    cells = cast(list[dict[str, int]], result["cells"])
    assert all(cell["citations_invalid"] == 0 and cell["citations_checked"] > 0 for cell in cells)
    written = json.dumps(result) + json.dumps(run_environment())
    written += "".join(p.read_text() for p in (tmp_path / "run").glob("*.jsonl"))
    assert "sk-or-secret-value" not in written


def test_e21_latency_rule_judges_short_queries_and_warns_on_long_ones() -> None:
    ms = {"a": 100.0, "b": 200.0, "c": 250.0, "d": 900.0, "e": 1400.0}
    tokens = {"a": 10, "b": 40, "c": 64, "d": 100, "e": 300}
    found = latency(ms, tokens)
    assert [(b.label, b.questions) for b in found.bands] == [
        ("1–32", 1),
        ("33–128", 3),
        ("over 128", 1),
    ]
    assert found.short_p95_ms is not None and found.short_p95_ms < 300
    assert found.long_p95_ms is not None and found.long_p95_ms > 1000
    report = confirmation_report([_fake_run("BeIR/scifact", 1)], 0.736)
    assert "S8t's p95" not in report  # short queries take 100 ms, so the limit holds
    assert "p95 1500 ms on queries over 64 tokens, over the 1000 ms target" in report


_DUMP = """<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/">
<page><title>Firm buys rival</title><ns>0</ns><id>1</id><revision><text>{{date|March 3, 2010}}
'''Acme''' bought {{w|Globex Corporation|Globex}}.&lt;ref&gt;{{source|url=x}}&lt;/ref&gt;
[[Image:a.jpg|thumb|Caption [http://e.com credit]]] The deal was [[w:Antitrust|reviewed]].
{| class="t"
| cell
|}
== Background ==
* Acme was founded in 1990.

{{publish}}
== Sources ==
* {{source|url=http://e.com|title=Acme}}
</text></revision></page>
<page><title>Draft</title><ns>0</ns><id>2</id><revision><text>{{date|March 3, 2010}} Draft text.
{{develop}}</text></revision></page>
<page><title>Boundary day</title><ns>0</ns><id>3</id><revision><text>{{date|December 16, 2024}}
Text. {{publish}}</text></revision></page>
<page><title>Old name</title><ns>0</ns><id>4</id><redirect title="Firm buys rival"/>
<revision><text>#REDIRECT [[Firm buys rival]]</text></revision></page>
<page><title>Talk:Firm buys rival</title><ns>1</ns><id>5</id>
<revision><text>Hi</text></revision></page>
</mediawiki>"""


def test_e22_wikinews_reads_published_licensed_articles_as_text(tmp_path: Path) -> None:
    dump = tmp_path / "dump.xml.bz2"
    dump.write_bytes(bz2.compress(_DUMP.encode()))
    domain = read_dump(dump)
    assert [doc.id for doc in domain.documents] == ["1"]
    assert domain.documents[0].title == "Firm buys rival"
    assert domain.documents[0].text == (
        "Acme bought Globex. The deal was reviewed.\n\nBackground\n\nAcme was founded in 1990."
    )
    assert domain.documents_excluded == {"2": "not published", "3": "no licence stated for its day"}
    assert domain.questions == []


def test_e23_legalbench_spans_map_across_unicode_forms(tmp_path: Path) -> None:
    raw = "Preamble.\n\nThe Licensee shall pay royalties quarterly.\n"
    folder = tmp_path / "corpus" / "cuad"
    folder.mkdir(parents=True)
    (folder / "LECLANCH\u00c9 AGREEMENT.txt").write_text(raw)
    start = raw.index("The Licensee")
    end = start + len("The Licensee shall pay royalties quarterly.")
    test = {
        "query": "When are royalties paid?",
        "snippets": [{"file_path": "cuad/LECLANCHE\u0301 AGREEMENT.txt", "span": [start, end]}],
    }
    (tmp_path / "benchmarks").mkdir()
    (tmp_path / "benchmarks" / "cuad.json").write_text(json.dumps({"tests": [test]}))
    domain = domain_sources.legalbench(tmp_path, ("cuad",))
    (question,) = domain.questions
    (gold,) = question.gold
    text = next(doc.text for doc in domain.documents if doc.id == gold.document)
    assert text[gold.start : gold.end] == "The Licensee shall pay royalties quarterly."
    assert domain.excluded == {}


def test_e24_package_questions_use_the_package_scorer_and_the_access_check(
    tmp_path: Path,
) -> None:
    domain = domain_sources.Domain("Aster fixture", [], {}, [], permissions=True)
    domain_sources.plain_document(
        "specs.md", "specs", "The Pro Max display is 6.9 inches.", domain, "md"
    )
    domain_sources.plain_document(
        "old.md", "old", "Old draft: the Pro Max display is 6.7.", domain, "md"
    )
    domain_sources.plain_document("notes.txt", "notes", "Battery notes only.", domain, "txt")
    package = PackageQuestion(
        "Q01",
        "spec",
        "Pro Max display size",
        "Pro Max screen size",
        True,
        (Evidence(frozenset({"specs.md"}), "6.9 inches", "6.9", "current", None),),
        frozenset({"old.md"}),
    )
    domain.questions.append(DomainQuestion("Q01", package.question, (Gold("specs.md"),)))
    domain.package_questions["Q01"] = package
    result = run_domain(domain, cast(ScaleEncoder, _DomainEncoder()), _offsets, tmp_path / "run")
    cells = cast(list[dict[str, Any]], result["cells"])
    s1 = next(c for c in cells if c["system"] == "S1" and c["budget"] == 8000)
    scores = s1["per_question"]["Q01"]
    assert scores["recall"] == 1.0 and scores["current_recall"] == 1.0
    assert scores["contamination"] == 1.0  # old.md also mentions the Pro Max display
    assert s1["access"]["unauthorized_units"] == 0 and s1["access"]["query_personas"] > 0


def test_e25_only_accepted_rewrites_are_paraphrases(tmp_path: Path) -> None:
    decisions = tmp_path / "decisions.jsonl"
    decisions.write_text(
        "\n".join(
            json.dumps({"id": qid, "rewrite": f"reworded {qid}", "decision": decision})
            for qid, decision in (("q1", "accept"), ("q2", "reject"), ("q3", "accept"))
        )
    )
    assert accepted_rewrites(decisions) == {"q1": "reworded q1", "q3": "reworded q3"}


def test_e26_title_context_drops_when_s8t_loses_to_s8_and_fallback_is_flagged() -> None:
    gain = _row("legal", 6, 3, 9, system="S8t", against="S1", p=0.001)
    rows = [gain, _row("legal", 1, 0.5, 2, system="S1t", against="S1")]
    averages = {"S8t": (5.0, 3.0, 7.0), "S7t": (4.0, 2.0, 6.0)}
    fast = {"S8t": 250.0, "S7t": 240.0}
    assert decide(rows, averages, fast, 0.023).title_context == "kept"
    title_loss = _row("legal", -4, -6, -1, system="S8t", against="S8")
    decision = decide([*rows, title_loss], averages, fast, 0.023)
    assert decision.title_context == "dropped"
    assert any("S8t against S8 in legal" in reason for reason in decision.reasons)
    below = _row("Aster 7 v2.1", -5.9, -12, 0.5, system="S7t", against="S1")
    assert fallback_warnings([below, gain]) == [
        "- S7t, the fallback default if the alias graph fails rule 2, is below S1 in "
        "Aster 7 v2.1 (original): -5.9 [-12.0, +0.5] (10↑ 2↓)"
    ]


def test_e27_a_subsampled_corpus_keeps_all_evidence_and_seeded_distractors() -> None:
    passages = {f"p{i}": "word " * 10 for i in range(100)}
    gold = {"p3", "p50"}

    def count(text: str) -> int:
        return len(text.split())

    kept = kept_passages(passages, gold, 200, count)
    assert gold <= kept and len(kept) == 20  # 20 passages of 10 tokens reach the limit
    assert kept == kept_passages(dict(reversed(passages.items())), gold, 200, count)


def test_e28_frozen_samples_refuse_changed_questions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(freeze, "QUESTIONS", tmp_path / "questions")
    monkeypatch.setattr(freeze, "FROZEN", tmp_path / "frozen.json")
    sample = [DomainQuestion("q1", "vitamin d", (Gold("p1"),)), DomainQuestion("q2", "zinc", ())]
    written = freeze.write_freeze(
        "abc123", {("BeIR/scifact", "original"): freeze.question_lines(sample)}, ["SEC"]
    )
    record = json.loads(written.read_text())
    assert record["commit"] == "abc123" and record["pending"] == ["SEC"]
    assert list(record["question_files"]) == [
        str(tmp_path / "questions" / "beir-scifact--original.jsonl")
    ]
    freeze.check_questions("BeIR/scifact", "original", sample)
    with pytest.raises(ValueError, match="questions changed"):
        freeze.check_questions("BeIR/scifact", "original", sample[:1])
    with pytest.raises(ValueError, match="no frozen sample"):
        freeze.check_questions("BeIR/arguana", "original", sample)


def test_e29_a_definition_names_its_whole_phrase_and_never_a_term_or_description() -> None:
    contract = (
        'This Agreement is among Northwind Owner Trust 2021-B (the "Issuer"), the Office of the '
        'Comptroller of the Currency (the "OCC") and Kestrel, Inc., a Delaware Corporation (the '
        '"Guarantor"). Sub will merge into the Company (the "Merger"). The other Party (the '
        '"Receiving Party") may act. Votes close before the Effective Time (the "Cutoff"). '
        '"Effective Time" means noon. A Subsidiary of Parent ("Merger Sub") joins, as does a '
        'wholly owned Subsidiary of Parent ("Merger Sub II"). It ends pursuant to Section 8 (the '
        '"Pre-Closing Period"). Common stock of SYBT (the "SYBT Common Stock") trades.'
    )
    graph = alias_graph([Document("k", "", "test", contract)])
    found = {(a.alias, a.name, a.scope) for a in graph.aliases if a.kind == "definition"}
    assert found == {
        ("Issuer", "Northwind Owner Trust 2021-B", "local"),
        ("OCC", "Office of the Comptroller of the Currency", "local"),
    }
    assert graph.expand("What may the OCC require?") == "What may the OCC require?"


def test_e29_a_surname_needs_the_whole_capitalised_name() -> None:
    text = (
        "Former National Security Advisor Jones says no. The Hindustan Times said yes. "
        "President Park Geun-hye spoke. As Clinton said, maybe. Harvard University says no. "
        "Prime Minister David Cameron spoke. Thomas Jefferson said so."
    )
    graph = alias_graph([Document("n", "", "test", text)])
    assert {(a.alias, a.name) for a in graph.aliases if a.kind == "person"} == {
        ("Cameron", "David Cameron"),
        ("Jefferson", "Thomas Jefferson"),
    }


def _sheet(tmp_path: Path) -> Path:
    sheet = tmp_path / "legal.csv"
    kinds = ["definition"] * 30 + ["person"] * 10 + ["short form"] * 10
    header = ["alias", "name", "kind", "scope", "document", "context", alias_ratings.ANSWER]
    rows = [[f"A{i}", f"N{i}", k, "local", "d", f"c{i}", ""] for i, k in enumerate(kinds)]
    write_sheet(sheet, header, rows)
    return sheet


def _opus(answers: list[str]) -> alias_ratings.Grader:
    def grader(prompt: str, name: str) -> Session:
        assert "Rating guide:" in prompt and "Row 50" in prompt and "scope" not in prompt
        rows = re.findall(r"^  alias: (A\d+)$", prompt, re.M)
        if name.endswith("pass1"):
            reply = [{"row": i + 1, "answer": a, "note": ""} for i, a in enumerate(answers)]
        else:  # the shuffled pass answers by alias, so its order must not matter
            reply = [
                {"row": i + 1, "answer": answers[int(al[1:])], "note": ""}
                for i, al in enumerate(rows)
            ]
        return Session(name, json.dumps(reply), Path("unused"))

    return grader


def _rate(path: Path, answer: Callable[[dict[str, str]], str]) -> None:
    rows = alias_ratings.read_sheet(path)
    for row in rows:
        row[alias_ratings.ANSWER] = answer(row)
    write_sheet(path, list(rows[0]), [list(row.values()) for row in rows])


def test_e29_fix_round_rules_from_the_failing_g1_sheets() -> None:
    def found(text: str) -> set[tuple[str, str, str]]:
        graph = alias_graph([Document("d", "", "t", text)])
        return {(a.alias, a.name, a.kind) for a in graph.aliases}

    law = (
        "The Board approved the Merger under the Ohio General Corporation Law of the State of "
        'Ohio (the "OGCL") and the Merger Agreement with Acme Holdings Inc. (the "Buyer").'
    )
    assert ("OGCL", "State of Ohio", "definition") not in found(law)
    assert ("Buyer", "Acme Holdings Inc.", "definition") in found(law)
    people = (
        "Former President Bush Jr. said no. The deficit grew, and Foreign Minister Lavrov "
        "met the minister. Chairman Ann Holt said yes."
    )
    names = {(alias, name) for alias, name, kind in found(people) if kind == "person"}
    assert ("Jr", "Bush Jr") not in names and ("Minister", "Foreign Minister") not in names
    assert ("Holt", "Ann Holt") in names
    family = (
        "Positioning: the Aster 7 family replaces the Aster 6 family (codename Heron). "
        "Aster 7 (codename K1) and Aster 7 Pro (codename K2) ship first."
    )
    codes = {(alias, name) for alias, name, kind in found(family) if kind == "codename"}
    assert ("Heron", "Aster 6 family") in codes and ("K1", "Aster 7") in codes


def test_e30_opus_ratings_stand_at_14_of_15_and_pass_at_45_of_50(tmp_path: Path) -> None:
    sheet = _sheet(tmp_path)
    alias_ratings.rate_with_opus(sheet, _opus(["no"] * 5 + ["yes"] * 45))
    check = alias_ratings.give_to_checker(sheet)
    checked = alias_ratings.read_sheet(check)
    assert len(checked) == 15 and all(r[alias_ratings.ANSWER] == "" for r in checked)
    assert check.read_text().startswith(f"# {alias_ratings.GUIDE[0]}")
    with pytest.raises(ValueError, match="answer yes or no"):
        alias_ratings.agreement(sheet)  # H1 has not rated yet
    opus = {
        r["alias"]: r[alias_ratings.ANSWER]
        for r in alias_ratings.read_sheet(alias_ratings.opus_sheet(sheet))
    }
    first = checked[0]["alias"]
    _rate(
        check,
        lambda r: (
            ("no" if opus[r["alias"]] == "yes" else "yes")
            if r["alias"] == first
            else opus[r["alias"]]
        ),
    )
    found, rater = alias_ratings.settled_precision(sheet)
    assert rater == "Opus (agreement 14 of 15)"
    assert (found.overall.correct, found.overall.rated, found.overall.passes) == (45, 50, True)
    assert found.by_kind["definition"] == Precision(25, 30)
    assert (
        not Precision(44, 50).passes and Precision(11, 12).passes and not Precision(10, 12).passes
    )


def test_e30_h1_rates_the_whole_sheet_when_opus_agrees_on_fewer_than_14(tmp_path: Path) -> None:
    sheet = _sheet(tmp_path)
    alias_ratings.rate_with_opus(sheet, _opus(["yes"] * 50))
    _rate(
        alias_ratings.give_to_checker(sheet), lambda r: "no" if int(r["alias"][1:]) % 3 else "yes"
    )
    assert alias_ratings.agreement(sheet)[0] < 14
    full = alias_ratings.give_to_checker(sheet, full=True)
    _rate(full, lambda r: "yes" if int(r["alias"][1:]) < 46 else "no")
    found, rater = alias_ratings.settled_precision(sheet)
    assert rater.startswith("H1") and (found.overall.correct, found.overall.rated) == (46, 50)


def test_e32_a_grading_session_is_refused_unless_its_own_record_shows_no_tools(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(claude_code.shutil, "which", lambda _: "/usr/bin/claude")
    calls: list[tuple[list[str], str]] = []

    def runner(tools: list[str]) -> claude_code.Runner:
        def run(command: list[str], prompt: str, folder: Path) -> str:
            calls.append((command, prompt))
            init = {
                "type": "system",
                "subtype": "init",
                "tools": tools,
                "mcp_servers": [],
                "model": "claude-opus-5-5",
                "cwd": str(folder),
                "additional_directories": [],
            }
            result = {"type": "result", "is_error": False, "result": "[]", "usage": {}}
            return json.dumps(init) + "\n" + json.dumps(result) + "\n"

        return run

    session = claude_code.grade("rate these", "g1-x", tmp_path, runner([]))
    command = calls[0][0]
    assert command[command.index("--tools") + 1] == "" and "--strict-mcp-config" in command
    assert json.loads(command[command.index("--mcp-config") + 1]) == {"mcpServers": {}}
    assert "rate these" not in " ".join(command) and calls[0][1] == "rate these"
    saved = json.loads(session.record.read_text())
    assert saved["tools"] == [] and saved["mcp_servers"] == [] and saved["prompt"] == "rate these"
    with pytest.raises(RuntimeError, match="not isolated: tools"):
        claude_code.grade("rate these", "g1-y", tmp_path, runner(["Read"]))
    assert not (tmp_path / "g1-y.json").exists()


def test_e30_an_alias_graph_failing_g1_cannot_be_the_default() -> None:
    rows = [_row(f"d{i}", 5, 2, 8) for i in range(6)]
    rows += [_row(f"d{i}", 2, 1, 3, against="S7t", p=0.001) for i in range(6)]
    args = (rows, {"S8t": (5.0, 3.0, 7.0), "S7t": (4.0, 2.0, 6.0)}, {"S8t": 250, "S7t": 240}, 0.02)
    assert decide(*args).outcome == "S8t is the default"
    failed = decide(*args, alias_failed=["LegalBench-RAG"])
    assert failed.outcome.startswith("S7t is the default")
    assert "the alias graph failed G1 in LegalBench-RAG" in failed.reasons


_FORM_INDEX = """Form Type   Company Name           CIK         Date Filed  File Name
---------------------------------------------------------------------------
10-K        ACME WIDGETS INC       1001        2025-03-01  edgar/data/1001/0001001-25-000001.txt
10-K/A      ACME WIDGETS INC       1001        2025-04-01  edgar/data/1001/0001001-25-000002.txt
10-K        ACME WIDGETS INC       1001        2025-12-20  edgar/data/1001/0001001-25-000009.txt
10-KT       BRIEF YEAR CORP        1002        2025-05-01  edgar/data/1002/0001002-25-000001.txt
10-K        NORTH BANK CORP        1003        2025-02-11  edgar/data/1003/0001003-25-000004.txt
"""


def test_e31_the_sec_population_is_each_companys_latest_original_10k() -> None:
    found = edgar.latest_per_company(edgar.original_ten_ks(_FORM_INDEX))
    assert {cik: f.accession for cik, f in found.items()} == {
        1001: "0001001-25-000009",
        1003: "0001003-25-000004",
    }
    assert found[1001].company == "ACME WIDGETS INC"
    assert [edgar.division(s) for s in ("0100", "3571", "6022", "9721", "", "9999")] == [
        "A",
        "D",
        "H",
        "J",
        None,
        "J",
    ]


def test_e31_the_draw_spreads_evenly_and_a_small_division_gives_all_it_has() -> None:
    assert edgar.allocate({"A": 1, "D": 50, "H": 50, "J": 0}, 9) == {"A": 1, "D": 4, "H": 4, "J": 0}
    divisions = {cik: ("A" if cik < 2 else "D" if cik < 100 else "H") for cik in range(200)}
    drawn = edgar.draw(divisions, 9)
    assert drawn == edgar.draw(dict(reversed(divisions.items())), 9)
    assert [divisions[c] for c in drawn].count("A") == 2 and len(drawn) == 9


def test_e31_edgar_waits_after_a_refusal_and_stops_after_three(tmp_path: Path) -> None:
    answers = iter([429, 200, 403, 403, 403])
    seen: list[str] = []

    def reply(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["User-Agent"])
        return httpx.Response(next(answers), content=b"<p>Item 1. Business</p>")

    waits: list[float] = []
    client = httpx.Client(transport=httpx.MockTransport(reply))
    sec = edgar.Edgar("Example Co ops@example.com", tmp_path, client, waits.append)
    path = sec.get("https://www.sec.gov/a.htm", "a.htm")
    assert path.read_bytes() == b"<p>Item 1. Business</p>" and 600 in waits
    assert sec.get("https://www.sec.gov/a.htm", "a.htm") == path  # cached: no request
    with pytest.raises(RuntimeError, match="refused 3 requests in a row"):
        sec.get("https://www.sec.gov/b.htm", "b.htm")
    assert set(seen) == {"Example Co ops@example.com"} and len(seen) == 5


def test_e31_a_filing_that_differs_from_its_pin_is_refused(tmp_path: Path) -> None:
    sec = edgar.Edgar(
        "Example Co ops@example.com",
        tmp_path,
        httpx.Client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, content=b"<p>Risk factors</p>")
            )
        ),
        lambda _: None,
    )
    item = {
        "company": "ACME",
        "filed": "2025-03-01",
        "accession": "0001-25-1",
        "url": "https://www.sec.gov/Archives/edgar/data/1/1/acme.htm",
    }
    pin = tmp_path / "pin.json"
    good = sha256(b"<p>Risk factors</p>").hexdigest()
    pin.write_text(json.dumps({"filings": [item | {"sha256": good}]}))
    domain = edgar.sec_filings(sec, pin)
    assert [d.title for d in domain.documents] == ["ACME 10-K filed 2025-03-01"]
    pin.write_text(json.dumps({"filings": [item | {"sha256": "0" * 64}]}))
    with pytest.raises(ValueError, match="differs from its pinned sha256"):
        edgar.sec_filings(sec, pin)


def test_overnight_report_names_the_default_and_marks_itself_provisional(tmp_path: Path) -> None:
    runs = [_fake_run(f"D{i}", i) | {"frozen": True} for i in range(3)]
    passing = {f"D{i}": DomainPrecision(Precision(48, 50), {}) for i in range(3)}
    notes = {"cost": ["- cost"], "missing": ["- none"], "decisions": ["- d"]}
    overnight_report(runs, passing, 1.0, notes, tmp_path)
    text = (tmp_path / "REPORT.md").read_text()
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    assert [h.split(". ", 1)[0] for h in headings] == [f"## {n}" for n in range(1, 8)]
    assert "PROVISIONAL until the H1 checks pass" in text
    # The fake alias graph gains nothing clear over S7t, so the frozen rule falls back to S7t.
    assert "**no (the fallback, S7t, becomes the default)**" in text
    assert "| D0 | original |" in text and (tmp_path / "report.md").exists()
    failing = passing | {"D1": DomainPrecision(Precision(30, 50), {})}
    overnight_report(runs, failing, 1.0, notes, tmp_path)
    assert "The alias graph fails G1 in: D1." in (tmp_path / "REPORT.md").read_text()


def test_e29_a_name_with_no_capital_initial_is_not_an_acronym_and_does_not_crash() -> None:
    text = 'the fund invests in units of the 401(k) plan ("Plan Units") and (the "401k").'
    graph = alias_graph([Document("d", "", "t", text)])
    assert all(a.alias != "401k" or a.kind != "short form" for a in graph.aliases)


def test_e32_a_usage_limit_waits_5_10_20_minutes_then_gives_up(tmp_path: Path) -> None:
    waits: list[float] = []
    replies = iter(["limited", "limited", "ok"])

    def run(command: list[str], prompt: str, folder: Path) -> str:
        init = {
            "type": "system",
            "subtype": "init",
            "tools": [],
            "mcp_servers": [],
            "model": "claude-opus-5-5",
            "cwd": str(folder),
            "additional_directories": [],
        }
        if next(replies, "limited") == "limited":
            result = {"type": "result", "is_error": True, "result": "Usage limit reached"}
        else:
            result = {"type": "result", "is_error": False, "result": "[]", "usage": {}}
        return json.dumps(init) + "\n" + json.dumps(result) + "\n"

    with patch.object(claude_code.shutil, "which", lambda _: "/usr/bin/claude"):
        session = claude_code.grade("p", "g", tmp_path, run, waits.append)
        assert session.text == "[]" and waits == [300, 600]
        waits.clear()
        with pytest.raises(RuntimeError, match="usage limit still reached"):
            claude_code.grade("p", "g2", tmp_path, run, waits.append)
    assert waits == [300, 600, 1200]
