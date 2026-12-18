"""Qwen3-0.6B indexing cost on one GPU (spec 004 NFR-1): an offline measurement that
produces no quality result."""

import logging
from pathlib import Path
from time import perf_counter

from connectors.search.scale_models import ScaleEncoder
from core.retrieval.corpus import Unit

LOG = logging.getLogger(__name__)
BATCH = 64
PROBE_UNITS = 256


def time_indexing(
    units: list[Unit], weights: Path, tokenizer: Path, usd_per_hour: float
) -> dict[str, object]:
    """Embed every unit on CUDA, as the CPU runs did (last-token pooling, 384 dimensions,
    272-token cap); return the wall time and USD per 1M indexed tokens."""
    encoder = ScaleEncoder(weights, tokenizer, 4, "last", batch=BATCH, device="cuda")
    texts = [unit.index_text for unit in units]
    # The first batches load kernels; time them apart so the rate reflects steady work.
    warm = perf_counter()
    encoder.embed(texts[:PROBE_UNITS])
    warmup_s = perf_counter() - warm
    start = perf_counter()
    for left in range(0, len(texts), 4096):
        encoder.embed(texts[left : left + 4096])
        LOG.info("%s: %s of %s units", weights.name, min(left + 4096, len(texts)), len(texts))
    seconds = perf_counter() - start
    tokens = sum(unit.tokens for unit in units)
    return {
        "weights": weights.name,
        "units": len(units),
        "tokens": tokens,
        "batch": BATCH,
        "warmup_seconds": warmup_s,
        "seconds": seconds,
        "usd_per_hour": usd_per_hour,
        "usd_per_1m_tokens": seconds / 3600 * usd_per_hour / (tokens / 1_000_000),
    }
