import json
from pathlib import Path

import pytest

from connectors.results.report import write_report
from connectors.search.lexical import Lexical
from core.retrieval.benchmark import Comparison, IndexBuild, Measurements, measure, serving_cost
from core.retrieval.corpus import Document, Question, unitize
from core.retrieval.stages import annotation_proxies, stage_status
from tests.test_scoring import offsets


def test_pilot_rate_uses_cpu_seconds() -> None:
    assert serving_cost(16, 2, 0.714 / (16 * 3600)) == pytest.approx(0.09916666667)


def test_resolution_proxy_groups_different_case_for_labeled_actor() -> None:
    proxy = annotation_proxies([("Alice met ALICE on 2026-12-17.", "2026-12-17", ("Alice",))])
    assert proxy["date_recall"] == 1
    assert proxy["actor_mentions"] == 2
    assert proxy["normalized_clusters"] == {"precision": 1, "recall": 1, "f1": 1}
    assert proxy["exact_clusters"] == {"precision": 1, "recall": 0.5, "f1": 2 / 3}


def test_fixture_report_has_relevance_citations_and_unavailable_teacher(tmp_path: Path) -> None:
    document = Document("p", "policy", "wiki", "café export")
    units = unitize([document], offsets)
    search = Lexical(units, tmp_path / "index")
    results = Measurements()
    measure(
        Comparison("example", "tiny", "test", "BM25", 10, 1, 1, IndexBuild(1, 1, search.bytes)),
        [
            Question("labeled", "export", "help", frozenset({"p"})),
            Question("unlabeled", "unrelated", "help", frozenset()),
        ],
        units,
        {"p": document},
        search.rank,
        0.714 / (16 * 3600),
        results,
    )
    write_report(
        tmp_path,
        results,
        {"licenses": [], "hardware": "test", "seed": 3, "threads": 1, "git_commit": None},
        {"test": ["labeled", "unlabeled"]},
        stage_status({"B1": "13 cited units"}),
    )
    saved = json.loads((tmp_path / "results.json").read_text())
    assert saved["comparisons"][0]["scorable"] == 1
    assert saved["comparisons"][0]["no_gold_queries"] == 1
    assert saved["comparisons"][0]["r20"] == 1
    assert saved["comparisons"][0]["invalid_citations"] == 0
    assert saved["stages"]["B4"]["status"] == "unverified"
    first = json.loads((tmp_path / "citations.jsonl").read_text().splitlines()[0])
    assert first["version"] == document.version and first["valid"]
    assert (tmp_path / "report.md").is_file() and (tmp_path / "splits.json").is_file()
