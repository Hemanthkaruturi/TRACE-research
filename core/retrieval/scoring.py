from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import log2

from core.retrieval.corpus import Unit, words


@dataclass(frozen=True)
class Hit:
    index: int
    score: float


def reciprocal_rank(*rankings: Sequence[Hit], limit: int = 256) -> list[Hit]:
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, 1):
            scores[hit.index] = scores.get(hit.index, 0.0) + 1 / (60 + rank)
    return [
        Hit(index, score)
        for index, score in sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:limit]
    ]


def rank_documents(hits: Iterable[Hit], units: Sequence[Unit]) -> list[str]:
    return list(dict.fromkeys(units[hit.index].source_id for hit in hits))


def recall(ranking: Sequence[str], gold: frozenset[str], n: int) -> float:
    return len(gold.intersection(ranking[:n])) / len(gold) if gold else 0.0


def ndcg(ranking: Sequence[str], gold: frozenset[str], n: int) -> float:
    if not gold:
        return 0.0
    dcg = sum(1 / log2(i + 2) for i, doc in enumerate(ranking[:n]) if doc in gold)
    ideal = sum(1 / log2(i + 2) for i in range(min(n, len(gold))))
    return dcg / ideal


def allowed(hits: Iterable[Hit], units: Sequence[Unit], allowed_ids: frozenset[str]) -> list[Hit]:
    return [hit for hit in hits if units[hit.index].source_id in allowed_ids]


def pack(hits: Sequence[Hit], units: Sequence[Unit], budget: int, method: str = "top") -> list[Hit]:
    packed, seen = [], set()
    used = 0
    for hit in hits:
        unit = units[hit.index]
        fingerprint = unit.evidence.strip().lower()
        if method == "dedup":
            fingerprint = fingerprint.removeprefix("archived copy.\n")
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
        if used + unit.tokens <= budget:
            packed.append(hit)
            used += unit.tokens
    return packed


def diverse(hits: Sequence[Hit], units: Sequence[Unit]) -> list[Hit]:
    initial = list(hits[:100])
    terms = {hit.index: words(units[hit.index].evidence) for hit in initial}
    ranked: list[Hit] = []
    penalty = dict.fromkeys(terms, 0.0)
    original_rank = {hit.index: rank for rank, hit in enumerate(initial)}
    while initial:
        best = max(
            initial,
            key=lambda item: (
                1 / (1 + original_rank[item.index] / 20) - 0.35 * penalty[item.index],
                -item.index,
            ),
        )
        initial.remove(best)
        ranked.append(best)
        best_terms = terms[best.index]
        for item in initial:
            candidate = terms[item.index]
            similarity = len(best_terms & candidate) / max(1, len(best_terms | candidate))
            penalty[item.index] = max(penalty[item.index], similarity)
    return ranked + list(hits[100:])


def best_passages(
    ranking: Sequence[Hit], units: Sequence[Unit], limit: int
) -> tuple[list[Hit], list[Hit]]:
    """Split a ranking into each document's first-ranked unit, up to `limit` documents,
    and every other hit in its original order."""
    best: list[Hit] = []
    seen: set[str] = set()
    for hit in ranking:
        source = units[hit.index].source_id
        if source not in seen and len(best) < limit:
            seen.add(source)
            best.append(hit)
    chosen = {hit.index for hit in best}
    return best, [hit for hit in ranking if hit.index not in chosen]
