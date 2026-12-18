import json
import socket
import threading
from pathlib import Path
from typing import Any, cast

import httpx
import numpy as np
import pytest
from tokenizers import Regex, Tokenizer, normalizers
from tokenizers.models import WordLevel

from config.teachers import TEACHERS, openrouter_key
from connectors.corpus.raw_files import raw_fixtures
from connectors.llm.teacher_run import earlier_answers, run_hosted_panel, run_panel
from connectors.search.scale_models import Entity, GLiNER, _session
from connectors.search.scale_reference import ReferenceModels, ReferenceSearch
from core.retrieval.annotations import alias_matches, orgforge_questions, parse_dates
from core.retrieval.corpus import Document, Question, Unit, make_tiers, unitize
from core.retrieval.routing import RoutingCard, card_aliases, evidence_by_source, promote_cards
from core.retrieval.scale import (
    cohort_summary,
    drop_ambiguous,
    evaluate,
    interval,
    partition,
    teacher_panel,
    without_sources,
)
from core.retrieval.scoring import Hit
from core.retrieval.teacher import allowed_teacher_ids, teacher_order
from core.retrieval.teacher_pool import bm25_pools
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


def test_teacher_order_keeps_unnamed_candidates_in_supplied_order() -> None:
    # A teacher that names only its top pick reorders the pool; it does not shrink it.
    assert teacher_order(["c"], ["a", "b", "c", "d"]) == ["c", "a", "b", "d"]
    assert teacher_order([], ["a", "b"]) == ["a", "b"]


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


def _openrouter(
    cost: float, seen: list[dict[str, object]], limited: int = 0
) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            endpoint = {
                "tag": "deepinfra/fp8",
                "quantization": "fp8",
                "pricing": {"prompt": "0.000001", "completion": "0.00001"},
            }
            return httpx.Response(200, json={"data": {"endpoints": [endpoint]}})
        seen.append(json.loads(request.content))
        if len(seen) <= limited:
            if len(seen) % 2:
                raise httpx.ReadTimeout("stalled", request=request)
            return httpx.Response(429, headers={"retry-after": "0"})
        return httpx.Response(
            200,
            json={
                "provider": "DeepInfra",
                "model": "served-model",
                "usage": {"cost": cost, "prompt_tokens": 50, "completion_tokens": 5},
                "choices": [{"message": {"content": '["b", "a"]'}}],
            },
        )

    return httpx.MockTransport(handle)


def _panel(path: Path, questions: int) -> Path:
    rows = [
        {
            "tier": "10M",
            "question_id": f"q{index}",
            "category": "simple",
            "question": "Which note?",
            "candidates": [
                {"source_id": "a", "evidence": "alpha"},
                {"source_id": "b", "evidence": "beta"},
            ],
            "gold_source_ids": ["a"],
            "cpu_variant_scores": {"BM25": {"recall20": 1.0, "ndcg10": 1.0}},
        }
        for index in range(questions)
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return path


def test_openrouter_teacher_records_cost_provider_and_ranking(tmp_path: Path) -> None:
    seen: list[dict[str, object]] = []
    events = list(
        run_hosted_panel("secret-key", _panel(tmp_path / "p.jsonl", 2), _openrouter(0.01, seen))
    )
    questions = [item for kind, item in events if kind == "question"]
    runtimes = [item for kind, item in events if kind == "runtime"]
    assert len(questions) == 2 * len(TEACHERS)
    assert questions[0]["ranked_source_ids"] == ["b", "a"]
    assert runtimes[0]["served_by"] == ["DeepInfra / served-model"]
    assert runtimes[-1]["spent_usd_total"] == pytest.approx(0.01 * 2 * len(TEACHERS))
    assert seen[0]["provider"] == {
        "order": ["deepinfra/fp8"],
        "allow_fallbacks": False,
        "require_parameters": True,
    }
    assert "secret-key" not in json.dumps(events)


def test_openrouter_teacher_waits_out_rate_limits_and_timeouts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("connectors.llm.openrouter._RATE_LIMIT_WAITS", (0.0,) * 5)
    seen: list[dict[str, object]] = []
    panel = _panel(tmp_path / "p.jsonl", 1)
    events = list(run_hosted_panel("secret-key", panel, _openrouter(0.01, seen, limited=2)))
    questions = [item for kind, item in events if kind == "question"]
    assert len(questions) == len(TEACHERS) and questions[0]["output_error"] is None
    assert len(seen) == len(TEACHERS) + 2
    with pytest.raises(httpx.HTTPError):
        list(run_hosted_panel("secret-key", panel, _openrouter(0.01, [], limited=99)))


def test_openrouter_teacher_reuses_answers_from_an_interrupted_run(tmp_path: Path) -> None:
    panel = _panel(tmp_path / "p.jsonl", 2)
    first: list[dict[str, object]] = []
    answers = [item for kind, item in run_hosted_panel("k", panel, _openrouter(0.01, first))]
    old = tmp_path / "answers.jsonl"
    rows = [a for a in answers if isinstance(a, dict) and "question_id" in a]
    rows[1]["output_error"] = "malformed"
    old.write_text("".join(json.dumps(row) + "\n" for row in rows))
    seen: list[dict[str, object]] = []
    events = list(run_hosted_panel("k", panel, _openrouter(0.01, seen), earlier_answers(old)))
    questions = [item for kind, item in events if kind == "question"]
    assert len(questions) == 2 * len(TEACHERS)
    # Only the errored answer is asked again.
    assert len(seen) == 1
    assert questions[0]["reused_from"] == str(old)


def test_openrouter_teacher_stops_before_the_cap(tmp_path: Path) -> None:
    seen: list[dict[str, object]] = []
    events = list(
        run_hosted_panel("secret-key", _panel(tmp_path / "p.jsonl", 3), _openrouter(9.999, seen))
    )
    kinds = [kind for kind, _ in events]
    assert len(seen) == 1
    assert kinds == ["question", "runtime", "stopped"]
    assert "US$10.00" in str(events[-1][1]["reason"])


def test_openrouter_key_missing_fails_with_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        openrouter_key(tmp_path / ".env")
    (tmp_path / ".env").write_text('OPENROUTER_API_KEY="from-file"\n')
    assert openrouter_key(tmp_path / ".env") == "from-file"


def test_ambiguous_source_ids_are_dropped_with_their_questions() -> None:
    docs = [
        Document("a", "Page", "confluence", "one"),
        Document("a", "Record", "hubspot", "two"),
        Document("b", "Note", "jira", "three"),
    ]
    kept, ambiguous = drop_ambiguous(docs)
    assert [doc.id for doc in kept] == ["b"]
    assert ambiguous == {"a"}
    questions = [
        Question("q1", "?", "simple", frozenset({"a", "b"})),
        Question("q2", "?", "simple", frozenset({"b"})),
    ]
    assert [q.id for q in without_sources(questions, ambiguous)] == ["q2"]


class _ParallelGist:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.active = self.peak = 0
        self.seen: list[str] = []

    def gist(self, text: str) -> str:
        with self.lock:
            self.active += 1
            self.peak = max(self.peak, self.active)
            self.seen.append(text)
        threading.Event().wait(0.002)
        with self.lock:
            self.active -= 1
        return "gist of " + text.split("\n")[0]


class _Fields:
    def extract(self, text: str) -> list[Entity]:
        return [Entity("person", "Ada", 0, 3)]


def test_routing_cards_gist_in_parallel_and_keep_document_order() -> None:
    gist = _ParallelGist()
    models = ReferenceModels(
        {}, cast("Any", None), cast("Any", None), cast("Any", _Fields()), cast("Any", gist), 4
    )
    search = ReferenceSearch(models, lambda text: [], lambda _name, _card: None)
    docs = [Document(f"d{index}", f"T{index}", "jira", "body") for index in range(300)]
    grouped = {doc.id: [0] for doc in docs if doc.id != "d7"}
    cards, build = search.routing_cards(docs, grouped)
    assert [card.source_id for card in cards] == [doc.id for doc in docs if doc.id != "d7"]
    assert cards[0].gist == "gist of T0" and cards[0].entities == ("Ada",)
    assert len(gist.seen) == 299 and gist.peak > 1
    assert build.elapsed > 0
    again, _ = search.routing_cards(docs[:10], grouped)
    assert len(gist.seen) == 299 and again == cards[:9]


class _Session:
    def run(self, _outputs: None, inputs: dict[str, Any]) -> list[Any]:
        words = len(inputs["text_positions"])
        scores = np.zeros((1, 4, words, 8))
        scores[0, 0, words - 1, 0] = 0.9
        return [scores]


def test_gliner_skips_words_that_tokenize_to_nothing() -> None:
    vocab = {"[UNK]": 0, "ada": 1, "met": 2}
    tokenizer = Tokenizer(WordLevel(vocab, "[UNK]"))
    tokenizer.normalizer = normalizers.Replace(Regex("[\\x00-\\x08]"), "")
    model = GLiNER.__new__(GLiNER)
    model.tokenizer = tokenizer
    model.session = cast("Any", _Session())
    text = "met \x00 \x02 Ada"
    found = model.extract(text)
    assert [(entity.label, entity.text) for entity in found] == [("person", "Ada")]
    assert text[found[0].start : found[0].end] == "Ada"


def test_bm25_pools_keep_bm25_order_and_count_missing_gold_as_a_miss() -> None:
    # E12: best unit per document in BM25 order; gold ranked 30th is outside the pool;
    # unlabelled questions are left out.
    units = [Unit(n, f"d{n // 2}", 0, 5, "v1", f"unit {n}", f"unit {n}", 3) for n in range(80)]
    hits = [Hit(n, 100.0 - n) for n in range(80)]
    questions = [
        Question("in", "q", "basic", frozenset({"d1"})),
        Question("missed", "q", "basic", frozenset({"d1", "d29"})),
        Question("none", "q", "basic", frozenset()),
    ]
    pools = list(bm25_pools(questions, lambda _query: hits, units))
    assert [pool["question_id"] for pool in pools] == ["in", "missed"]
    candidates = cast("list[dict[str, object]]", pools[0]["candidates"])
    assert [c["source_id"] for c in candidates] == [f"d{n}" for n in range(24)]
    assert candidates[1]["evidence"] == "unit 2"
    scores = cast("dict[str, dict[str, float]]", pools[1]["cpu_variant_scores"])["BM25"]
    assert scores["recall20"] == pytest.approx(0.5)
    assert scores["ndcg10"] < 1.0


def test_cuda_encoder_refuses_a_silent_cpu_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A GPU timing that ONNX Runtime quietly ran on the CPU would understate GPU speed.
    class Fallback:
        def __init__(self, *_args: object, **_kwargs: object) -> None:
            pass

        def get_providers(self) -> list[str]:
            return ["CPUExecutionProvider"]

    monkeypatch.setattr("connectors.search.scale_models.ort.InferenceSession", Fallback)
    with pytest.raises(ValueError, match="CUDAExecutionProvider is not available"):
        _session(tmp_path / "model.onnx", 1, "cuda")
    assert isinstance(_session(tmp_path / "model.onnx", 1), Fallback)
