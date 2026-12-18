"""BM25 candidate pools on the 10M tier for the open-weight teacher (spec 002 FR-7)."""

import json
import logging
from pathlib import Path

from connectors.corpus.baseline import Baseline, tier_units
from connectors.search.lexical import Lexical
from core.retrieval.corpus import Question
from core.retrieval.teacher_pool import bm25_pools

LOG = logging.getLogger(__name__)
TIER = "10M"


def teacher_pools(
    baseline: Baseline,
    document_path: Path,
    holdout: list[Question],
    tokenizer: Path,
    output: Path,
) -> int:
    """Write one pool per labelled holdout question to `output`; return the row count."""
    _, units = tier_units(baseline, document_path, tokenizer, TIER)
    lexical = Lexical(units, output.parent / "bm25")
    LOG.info("Teacher pools: %s holdout questions over %s units", len(holdout), len(units))
    written = 0
    with output.open("w") as rows:
        for pool in bm25_pools(holdout, lexical.rank, units):
            rows.write(json.dumps(pool, ensure_ascii=False) + "\n")
            written += 1
    return written
