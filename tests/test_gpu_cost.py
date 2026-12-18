import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import cast

import numpy as np

from connectors.results.environment import environment_line, run_environment
from connectors.search.gpu_cost import cpu_reference, precision_check
from connectors.search.lexical import Lexical
from connectors.search.scale_models import ScaleEncoder, Vectors
from core.retrieval.corpus import Document, Question, unitize

WORDS = [f"term{index}" for index in range(12)]


class Encoder:
    """Stands in for the ONNX encoder: a query for term i points at unit i, or at unit 0."""

    def __init__(self, faithful: bool) -> None:
        self.faithful = faithful

    def embed(self, items: Sequence[str], query: bool = False) -> Vectors:
        rows = np.zeros((len(items), len(WORDS)), dtype=np.float32)
        for row, item in enumerate(items):
            rows[row, WORDS.index(item) if self.faithful else 0] = 1
        return rows


def test_precision_check_catches_a_file_that_retrieves_worse(tmp_path: Path) -> None:
    docs = [Document(f"d{i}", f"Doc {i}", "jira", f"{word} body") for i, word in enumerate(WORDS)]
    units = unitize(docs, lambda text: [m.span() for m in re.finditer(r"\S+", text)])
    questions = [
        Question(f"q{i}", word, "basic", frozenset({f"d{i}"})) for i, word in enumerate(WORDS)
    ]
    matrix = np.eye(len(units), len(WORDS), dtype=np.float32)
    cpu = {
        variant: {q.id: {"recall8k": 1.0, "ndcg10": 1.0} for q in questions}
        for variant in ("dense / qwen3-0.6b", "hybrid / qwen3-0.6b")
    }
    rows = precision_check(
        questions,
        docs,
        units,
        Lexical(units, tmp_path / "bm25"),
        {
            "int8": (cast("ScaleEncoder", Encoder(True)), matrix),
            "full precision": (cast("ScaleEncoder", Encoder(False)), matrix),
        },
        cpu,
    )
    cells = {(row["weights"], row["variant"]): row for row in rows}
    worse = cells["full precision − int8", "dense / qwen3-0.6b"]["ndcg10"]
    assert isinstance(worse, dict)
    assert worse["value"] < 0
    assert worse["high"] < 0
    for variant in ("dense / qwen3-0.6b", "hybrid / qwen3-0.6b"):
        same = cells["int8 on GPU − int8 on c3 CPU", variant]
        assert (
            same["recall8k"] == same["ndcg10"] == {"n": 12, "value": 0.0, "low": 0.0, "high": 0.0}
        )


def test_cpu_reference_reads_the_fixes_run_10m_rows(tmp_path: Path) -> None:
    def row(variant: str, cohort: str = "10M / original") -> dict[str, object]:
        interval = {"value": 0.9, "low": 0.8, "high": 1.0}
        return {
            "cohort": cohort,
            "variant": variant,
            "corpus_tokens": 10_000_000,
            "metrics": {"recall8k": interval, "ndcg10": interval},
            "resources": {"build_elapsed_s": 15190.0, "index_usd_per_1m_tokens": 0.301},
            "per_query": {"q": {"recall8k": 1.0}},
        }

    comparisons = [
        row("dense / qwen3-0.6b"),
        row("hybrid / qwen3-0.6b"),
        row("dense / qwen3-0.6b", "20M / original"),
    ]
    (tmp_path / "results.json").write_text(json.dumps({"comparisons": comparisons}))
    summary, scores = cpu_reference(tmp_path)
    assert summary["usd_per_1m_tokens"] == 0.301
    assert summary["tokens"] == 10_000_000
    assert set(scores) == {"dense / qwen3-0.6b", "hybrid / qwen3-0.6b"}


def test_run_record_flags_a_swapped_runtime_and_uncommitted_files() -> None:
    environment = run_environment()
    assert "pytest" in cast("dict[str, str]", environment["packages"])
    assert isinstance(environment["uncommitted"], list)
    line = environment_line(
        {
            "environment": {
                "python": "3.12.3",
                "uncommitted": ["M pyproject.toml", "M uv.lock"],
                "packages": {"numpy": "2.0", "onnxruntime-gpu": "1.32.0"},
            }
        }
    )
    assert "onnxruntime-gpu 1.32.0" in line
    assert "uncommitted changes to pyproject.toml, uv.lock" in line
    assert environment_line({}) == "Environment: not recorded by this run's code."
