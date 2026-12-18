"""BM25 candidate pools for the open-weight teacher reference (spec 002 FR-7)."""

from collections.abc import Iterator, Sequence

from core.retrieval.benchmark import Ranker
from core.retrieval.corpus import Question, Unit
from core.retrieval.scoring import Hit, ndcg, recall


def bm25_pools(
    questions: Sequence[Question], rank: Ranker, units: Sequence[Unit], size: int = 24
) -> Iterator[dict[str, object]]:
    """One teacher row per labelled question: BM25's top documents in BM25 order, each shown
    by its best unit, with BM25's own scores on that order (spec 002 FR-7)."""
    for question in questions:
        if question.gold:
            yield _bm25_pool(question, rank(question.text), units, size)


def _bm25_pool(
    question: Question, hits: Sequence[Hit], units: Sequence[Unit], size: int
) -> dict[str, object]:
    best: dict[str, Unit] = {}
    for hit in hits:
        unit = units[hit.index]
        best.setdefault(unit.source_id, unit)
        if len(best) == size:
            break
    order = list(best)
    return {
        "tier": "10M",
        "question_id": question.id,
        "question": question.text,
        "category": question.category,
        "gold_source_ids": sorted(question.gold),
        "candidates": [
            {
                "source_id": unit.source_id,
                "version": unit.version,
                "start": unit.start,
                "end": unit.end,
                "evidence": unit.evidence,
            }
            for unit in best.values()
        ],
        "cpu_variant_scores": {
            "BM25": {
                "recall20": recall(order, question.gold, 20),
                "ndcg10": ndcg(order, question.gold, 10),
            }
        },
    }
