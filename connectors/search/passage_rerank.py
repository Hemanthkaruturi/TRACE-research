"""The reranker over each document's best passage (RFC-0003 §4), shared by both tracks."""

from collections.abc import Callable, Sequence

from connectors.search.scale_models import ProfileReranker, ProfileSettings
from core.retrieval.corpus import Unit
from core.retrieval.scoring import Hit, best_passages

type Ranker = Callable[[str], list[Hit]]
# A 256-token passage, its title and a typical query fit within 320 tokens (RFC-0003 §4).
BEST_PASSAGE = ProfileSettings(cap=320, batch=20, bucket=True, threads=16)
BEST_PASSAGE_DOCUMENTS = 20


def rerank_best_passages(
    reranker: ProfileReranker,
    settings: ProfileSettings,
    source: Ranker,
    units: Sequence[Unit],
    best: bool,
) -> Ranker:
    def rank(query: str) -> list[Hit]:
        ranking = source(query)
        if not best:
            return reranker.score(query, ranking, units, settings)[0]
        chosen, rest = best_passages(ranking, units, BEST_PASSAGE_DOCUMENTS)
        return reranker.score(query, chosen, units, settings)[0] + rest

    return rank
