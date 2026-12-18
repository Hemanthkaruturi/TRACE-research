from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np
from lightgbm import LGBMRanker

from connectors.search.models import Matrix
from connectors.search.scale_models import ScaleEncoder, Vectors
from core.retrieval.corpus import Unit, words
from core.retrieval.routing import RoutingCard
from core.retrieval.scale import Cohort
from core.retrieval.scoring import Hit

FEATURES = ("bm25", "dense", "overlap", "field_matches", "source_type", "age_days")
_SOURCE_COLUMN = FEATURES.index("source_type")
CANDIDATES = 100

type DenseScores = Callable[[str, Sequence[int]], Sequence[float]]


def dense_scores(encoder: ScaleEncoder, matrix: Vectors) -> DenseScores:
    """The dense similarity of a query to the given units, for the flat ranker's features."""

    def score(query: str, ids: Sequence[int]) -> list[float]:
        vector = encoder.embed([query], query=True)[0]
        return [float(value) for value in np.asarray(matrix[list(ids)]) @ vector]

    return score


def _latest(card: RoutingCard) -> date | None:
    found = []
    for value in card.fields:
        try:
            found.append(date.fromisoformat(value))
        except ValueError:
            continue
    return max(found, default=None)


@dataclass(frozen=True)
class DocumentFacts:
    field_words: dict[str, frozenset[str]]
    source_code: dict[str, int]
    age_days: dict[str, float]

    @classmethod
    def from_cards(
        cls, cards: Mapping[str, RoutingCard], sources: Mapping[str, str]
    ) -> "DocumentFacts":
        """Facts per document: field words without gists or entity resolution, source type code,
        and days before the tier's newest extracted date."""
        latest = {key: _latest(card) for key, card in cards.items()}
        newest = max((value for value in latest.values() if value), default=None)
        codes = {name: code for code, name in enumerate(sorted(set(sources.values())))}
        return cls(
            {key: words(" ".join((*card.fields, *card.entities))) for key, card in cards.items()},
            {key: codes[name] for key, name in sources.items()},
            {
                key: float((newest - value).days) if newest and value else float("nan")
                for key, value in latest.items()
            },
        )


def flat_features(
    query: str,
    hits: Sequence[Hit],
    dense: Sequence[float],
    units: Sequence[Unit],
    facts: DocumentFacts,
    extra: Callable[[str, Unit], float] | None = None,
) -> Matrix:
    """The RFC-0003 features, plus one extra column when `extra` is given (spec 004's
    product match)."""
    asked = words(query)
    rows = []
    for hit, cosine in zip(hits, dense, strict=True):
        unit = units[hit.index]
        source = unit.source_id
        rows.append(
            (
                hit.score,
                cosine,
                len(asked & words(unit.index_text)),
                len(asked & facts.field_words.get(source, frozenset())),
                facts.source_code[source],
                facts.age_days.get(source, float("nan")),
                *(() if extra is None else (extra(query, unit),)),
            )
        )
    width = len(FEATURES) + (extra is not None)
    return np.asarray(rows, dtype=np.float32).reshape(-1, width)


class FlatRanker:
    """LambdaMART over BM25's top candidates, trained on the exposed cohort only."""

    def __init__(
        self,
        cohort: Cohort,
        lexical: Callable[[str], list[Hit]],
        dense: DenseScores,
        units: Sequence[Unit],
        facts: DocumentFacts,
        seed: int,
        extra: Callable[[str, Unit], float] | None = None,
    ) -> None:
        self.lexical, self.dense, self.units, self.facts = lexical, dense, units, facts
        self.extra = extra
        queries, labels, sizes = [], [], []
        for question in cohort.exposed:
            if not question.gold:
                continue
            hits = lexical(question.text)[:CANDIDATES]
            target = [int(units[hit.index].source_id in question.gold) for hit in hits]
            if not any(target) or all(target):
                continue
            queries.append(self._features(question.text, hits))
            labels.extend(target)
            sizes.append(len(target))
        if len(sizes) < 3:
            raise ValueError("Fewer than three development queries have mixed relevance labels")
        self.examples = len(labels)
        self.model = LGBMRanker(
            objective="lambdarank",
            n_estimators=20,
            min_child_samples=5,
            num_leaves=7,
            n_jobs=2,
            random_state=seed,
            verbosity=-1,
        )
        self.model.fit(
            np.concatenate(queries), labels, group=sizes, categorical_feature=[_SOURCE_COLUMN]
        )

    def _features(self, query: str, hits: Sequence[Hit]) -> Matrix:
        return flat_features(
            query,
            hits,
            self.dense(query, [hit.index for hit in hits]),
            self.units,
            self.facts,
            self.extra,
        )

    def rank(self, query: str) -> list[Hit]:
        ranking = self.lexical(query)
        chosen = ranking[:CANDIDATES]
        if not chosen:
            return []
        scores = np.asarray(self.model.predict(self._features(query, chosen)))
        order = np.argsort(-scores, kind="stable")
        return [Hit(chosen[i].index, float(scores[i])) for i in order] + ranking[CANDIDATES:]
