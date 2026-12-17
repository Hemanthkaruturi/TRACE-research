import socket
from pathlib import Path

import httpx
import pytest

from connectors.corpus.raw_files import raw_fixtures
from connectors.llm.teacher_run import run_panel
from core.retrieval.annotations import alias_matches, orgforge_questions, parse_dates
from core.retrieval.corpus import Document, Question, make_tiers, unitize
from core.retrieval.routing import RoutingCard, card_aliases, evidence_by_source, promote_cards
from core.retrieval.scale import cohort_summary, evaluate, interval, partition, teacher_panel
from core.retrieval.scoring import Hit
from core.retrieval.teacher import allowed_teacher_ids
from tests.test_scoring import offsets


def test_partition_and_evidence_denominators() -> None:
    questions = [
        Question("old", "a", "basic", frozenset({"doc"})),
        Question("fresh", "b", "conflicting", frozenset({"doc", "lost"})),
        Question("no-label", "c", "high_level", frozenset()),
    ]
    cohort = partition(questions, ["old"])
    stats = cohort_summary(cohort.holdout, frozenset({"doc"}))
    assert stats["labeled"] == stats["unlabeled"] == 1
    assert stats["unresolved_document_ids"] == ["lost"]
    assert teacher_panel(cohort.holdout, 17, 2) == teacher_panel(cohort.holdout[::-1], 17, 2)
    with pytest.raises(ValueError, match="Duplicate"):
        partition(questions, ["old", "old"])
    with pytest.raises(ValueError, match="nonempty subset"):
        partition(questions, ["unknown"])


def test_bootstrap_paired_percentiles_are_deterministic() -> None:
    scores = {"q1": 0.0, "q2": 0.5, "q3": 1.0}
    assert interval(scores, 5, repeat=100) == interval(
        dict(reversed(list(scores.items()))), 5, repeat=100
    )
    for statistic in ("mean", "p95"):
        assert interval(scores, 5, repeat=100, statistic=statistic, paired=scores) == {
            "n": 3,
            "value": 0.0,
            "low": 0.0,
            "high": 0.0,
        }
    with pytest.raises(ValueError, match="identical question IDs"):
        interval(scores, 5, paired={"q1": 1})


def test_nested_tiers_and_deduplicated_retrieval() -> None:
    public = Document("a", "Policy", "wiki", "allow café exports")
    restricted = Document("b", "", "mail", "private evidence")
    tiers = make_tiers([public, restricted], frozenset({"a"}), [1, 30], len)
    assert tiers[1][0] == [public]
    assert tiers[30][0] == [public, restricted]
    units = unitize([public, restricted], offsets, size=10)
    result = evaluate(
        [Question("q", "exports", "basic", frozenset({"a"}))],
        units,
        {"a": public, "b": restricted},
        lambda _: [Hit(0, 2), Hit(1, 1), Hit(2, 0)],
    )
    assert result.metrics["q"]["precision10"] == pytest.approx(0.1)
    assert result.metrics["q"]["recall8k"] == 1
    assert result.audit["invalid_citations"] == result.audit["unauthorized_units"] == 0


def test_raw_parser_and_timestamp_fixture(tmp_path: Path) -> None:
    entries = raw_fixtures(tmp_path)
    assert {entry["format"] for entry in entries} == {"txt", "html", "eml", "pdf"}
    assert all(entry["span_resolves"] for entry in entries)
    assert parse_dates("2026-04-11T19:32:00Z and May 2, 2026. Invalid 2026-50-02.") == {
        "2026-04-11",
        "2026-05-02",
    }
    assert alias_matches("Global Logistics Services", "GLS", acronym=True)
    assert not alias_matches("Thomas Hale", "Martin Hale", acronym=True)


def test_orgforge_evidence_maps_to_original_sources() -> None:
    records = [
        {
            "doc_id": "event-1",
            "title": "Status update",
            "body": "Alice recorded a status update.",
            "day": 6,
            "actors": ["Alice"],
            "doc_type": "event",
        },
        {
            "doc_id": "event-2",
            "title": "Status update",
            "body": "Alice confirmed a status update.",
            "day": 6,
            "actors": ["Alice"],
            "doc_type": "event",
        },
    ]
    generated, docs = orgforge_questions(records, 1, 300)
    assert len(generated) == 1
    assert generated[0].gold == docs.keys() == {"event-1", "event-2"}
    assert "simulation day 6" in generated[0].text


def test_routing_promotes_only_permitted_current_source_units() -> None:
    public = Document("public", "Budget", "support", "Public billing guide")
    restricted = Document("restricted", "Notes", "legal", "Restricted finance note")
    units = unitize([public, restricted], offsets, size=100)
    grouped = evidence_by_source(units)
    cards = [
        RoutingCard(public.id, public.version, public.title, ("support",), "Billing", ("GLS",)),
        RoutingCard(
            restricted.id,
            restricted.version,
            restricted.title,
            (),
            "Finance",
            ("Global Logistics Services",),
        ),
        RoutingCard(public.id, "stale", "Stale note", (), "Closed", ()),
    ]
    aliases = card_aliases(cards)
    assert cards[0].text(aliases).endswith("Billing")
    assert "global logistics services" in cards[0].text(aliases)
    assert cards[0].text(aliases, include_gist=False).endswith("global logistics services")
    assert cards[0].text(aliases, resolve_entities=False).endswith("GLS\nBilling")
    ranked = promote_cards(
        [Hit(1, 1)],
        [Hit(2, 3), Hit(1, 2), Hit(0, 1)],
        cards,
        units,
        grouped,
        lambda ids: [Hit(index, 0.5) for index in ids],
        frozenset({public.id}),
    )
    assert [hit.index for hit in ranked] == [0]
    assert units[0].resolves(public)
    assert (
        promote_cards(
            [],
            [Hit(2, 1)],
            cards,
            units,
            grouped,
            lambda ids: [Hit(index, 1) for index in ids],
        )
        == []
    )


def test_teacher_discards_invented_source_ids_and_keeps_order() -> None:
    assert allowed_teacher_ids(
        '["second", "invented", "first", "second"]', ["first", "second"]
    ) == (["second", "first"], 1)
    with pytest.raises(ValueError, match="JSON array"):
        allowed_teacher_ids('{"source": "first"}', ["first"])


def test_teacher_fails_closed_without_gpu_or_local_endpoint(tmp_path: Path) -> None:
    weights = tmp_path / "teacher.gguf"
    weights.write_bytes(b"weights")
    panel = tmp_path / "panel.jsonl"
    panel.write_text("")
    with pytest.raises(ValueError, match="supplied GPU"):
        next(run_panel(8080, weights, " ", panel))
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        closed_port = probe.getsockname()[1]
    with pytest.raises(httpx.ConnectError):
        next(run_panel(closed_port, weights, "reference GPU", panel))
