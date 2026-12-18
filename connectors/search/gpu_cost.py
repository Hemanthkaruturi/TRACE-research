"""Qwen3-0.6B indexing cost on one GPU, and whether the int8 file the CPU runs use retrieves as
well as full precision (spec 004 NFR-1, T011)."""

import json
import logging
from collections.abc import Mapping, Sequence
from pathlib import Path
from time import perf_counter
from typing import cast

import numpy as np

from config.sources import SEED
from connectors.search.lexical import Lexical
from connectors.search.scale_models import ScaleEncoder, Vectors
from connectors.search.scale_reference import top_hits
from core.retrieval.benchmark import Ranker
from core.retrieval.corpus import Document, Question, Unit
from core.retrieval.scale import ScaleMeasurements, evaluate, paired_difference, summarize
from core.retrieval.scoring import Hit, reciprocal_rank

LOG = logging.getLogger(__name__)
BATCH = 64
PROBE_UNITS = 256
METRICS = ("recall8k", "ndcg10")


VARIANTS = ("dense / qwen3-0.6b", "hybrid / qwen3-0.6b")
PerQuery = Mapping[str, Mapping[str, float]]


def cpu_reference(fixes_run: Path) -> tuple[dict[str, object], dict[str, PerQuery]]:
    """The c3 CPU's int8 Qwen3-0.6B cost and per-question scores at 10M, from the fixes run."""
    rows = {
        row["variant"]: row
        for row in json.loads((fixes_run / "results.json").read_text())["comparisons"]
        if row["cohort"] == "10M / original" and row["variant"] in VARIANTS and "metrics" in row
    }
    dense = rows["dense / qwen3-0.6b"]
    summary: dict[str, object] = {
        "fixes_run": str(fixes_run),
        "tokens": dense["corpus_tokens"],
        "build_elapsed_s": dense["resources"]["build_elapsed_s"],
        "usd_per_1m_tokens": dense["resources"]["index_usd_per_1m_tokens"],
    } | {
        variant: {metric: rows[variant]["metrics"][metric] for metric in METRICS}
        for variant in VARIANTS
    }
    return summary, {variant: rows[variant]["per_query"] for variant in VARIANTS}


def time_indexing(
    units: list[Unit], weights: Path, tokenizer: Path, usd_per_hour: float, matrix_path: Path
) -> tuple[dict[str, object], ScaleEncoder, Vectors]:
    """Embed every unit on CUDA, as the CPU runs did (last-token pooling, 384 dimensions,
    272-token cap); return the wall time, USD per 1M indexed tokens and the vectors."""
    encoder = ScaleEncoder(weights, tokenizer, 4, "last", batch=BATCH, device="cuda")
    texts = [unit.index_text for unit in units]
    # The first batches load kernels; time them apart so the rate reflects steady work.
    warm = perf_counter()
    encoder.embed(texts[:PROBE_UNITS])
    warmup_s = perf_counter() - warm
    matrix = np.empty((len(texts), encoder.width), dtype=np.float32)
    start = perf_counter()
    for left in range(0, len(texts), 4096):
        matrix[left : left + 4096] = encoder.embed(texts[left : left + 4096])
        LOG.info("%s: %s of %s units", weights.name, min(left + 4096, len(texts)), len(texts))
    seconds = perf_counter() - start
    np.save(matrix_path, matrix)
    tokens = sum(unit.tokens for unit in units)
    timing: dict[str, object] = {
        "weights": weights.name,
        "providers": encoder.session.get_providers(),
        "units": len(units),
        "tokens": tokens,
        "batch": BATCH,
        "warmup_seconds": warmup_s,
        "seconds": seconds,
        "usd_per_hour": usd_per_hour,
        "usd_per_1m_tokens": seconds / 3600 * usd_per_hour / (tokens / 1_000_000),
        "vectors": matrix_path.name,
    }
    return timing, encoder, matrix


def _rankers(encoder: ScaleEncoder, matrix: Vectors, lexical: Lexical) -> dict[str, Ranker]:
    def dense(query: str) -> list[Hit]:
        return top_hits(matrix, encoder.embed([query], query=True)[0])

    return {
        "dense / qwen3-0.6b": dense,
        "hybrid / qwen3-0.6b": lambda query: reciprocal_rank(lexical.rank(query), dense(query)),
    }


def precision_check(
    questions: Sequence[Question],
    docs: Sequence[Document],
    units: Sequence[Unit],
    lexical: Lexical,
    encoded: Mapping[str, tuple[ScaleEncoder, Vectors]],
    cpu: Mapping[str, PerQuery],
) -> list[dict[str, object]]:
    """Each weight file's quality on the same questions, full precision minus int8 paired per
    question (a faster file that retrieves worse is not a saving), and int8 on the GPU minus
    int8 on the CPU, which should be close to zero if the GPU leaves results unchanged."""
    sources = {doc.id: doc for doc in docs}
    measured: dict[tuple[str, str], ScaleMeasurements] = {}
    rows: list[dict[str, object]] = []
    for label, (encoder, matrix) in encoded.items():
        for variant, rank in _rankers(encoder, matrix, lexical).items():
            measured[label, variant] = evaluate(questions, units, sources, rank)
            summary = cast(
                "dict[str, object]", summarize(measured[label, variant], questions, SEED)["all"]
            )
            rows.append(
                {"weights": label, "variant": variant}
                | {metric: summary[metric] for metric in METRICS}
            )
    for variant in VARIANTS:
        int8 = measured["int8", variant].metrics
        for label, other in (
            ("full precision − int8", measured["full precision", variant].metrics),
            ("int8 on GPU − int8 on c3 CPU", None),
        ):
            changed, base = (other, int8) if other is not None else (int8, cpu[variant])
            rows.append(
                {"weights": label, "variant": variant}
                | {metric: _paired(changed, base, metric) for metric in METRICS}
            )
    return rows


def _paired(changed: PerQuery, base: PerQuery, metric: str) -> dict[str, float | int | None]:
    return paired_difference(
        {key: value[metric] for key, value in changed.items() if metric in value},
        {key: value[metric] for key, value in base.items() if metric in value and key in changed},
        SEED,
    )
