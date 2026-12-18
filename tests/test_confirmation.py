"""Spec 005 evals (specs/005-cross-domain-confirmation/evals.md)."""

import re
from pathlib import Path

import httpx
import pytest

from config.domains import REGISTER
from connectors.corpus import domain_sources
from connectors.corpus.web_text import html_blocks
from core.retrieval.aliases import AliasGraph, alias_graph
from core.retrieval.confirmation import Comparison, compare, decide, domain_average, holm
from core.retrieval.context import no_frame, title_frame
from core.retrieval.corpus import Document, table_units, unitize


def _no_network(*args: object, **kwargs: object) -> None:
    raise AssertionError("the loader reached the network")


@pytest.mark.parametrize(
    "name",
    ["not-registered/dataset", "BeIR/fiqa", "yixuantt/MultiHopRAG", "BeIR/scifact"],
)
def test_e12_uncleared_sources_are_refused_before_any_request(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Unregistered, excluded, pending legal, and usable but not yet pinned.
    monkeypatch.setattr(httpx, "stream", _no_network)
    with pytest.raises(ValueError, match=name.replace("/", ".")):
        domain_sources.fetch_source(name, "corpus.jsonl.gz", tmp_path)


def test_e12_register_lists_every_verdict() -> None:
    verdicts = {source.verdict for source in REGISTER}
    assert verdicts == {"usable", "dropped", "excluded", "pending"}
    assert all(source.evidence.startswith("https://") for source in REGISTER)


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
