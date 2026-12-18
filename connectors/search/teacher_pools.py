"""BM25 candidate pools on the 10M tier for the open-weight teacher (spec 002 FR-7)."""

import json
import logging
from pathlib import Path

from tokenizers import Tokenizer

from connectors.corpus.baseline import Baseline, select_documents
from connectors.search.lexical import Lexical
from core.retrieval.corpus import Question, unitize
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
    raw = Tokenizer.from_file(str(tokenizer))
    raw.no_padding()
    raw.no_truncation()
    docs = select_documents(document_path, baseline.tiers[TIER])
    units = unitize(
        [docs[key] for key in baseline.tiers[TIER]],
        lambda text: raw.encode(text, add_special_tokens=False).offsets,
    )
    lexical = Lexical(units, output.parent / "bm25")
    LOG.info("Teacher pools: %s holdout questions over %s units", len(holdout), len(units))
    written = 0
    with output.open("w") as rows:
        for pool in bm25_pools(holdout, lexical.rank, units):
            rows.write(json.dumps(pool, ensure_ascii=False) + "\n")
            written += 1
    return written
