import logging
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter, process_time

import numpy as np
from numpy.lib.format import open_memmap

from config.sources import SEED, USD_PER_CPU_SECOND
from connectors.llm.local import LocalChat
from connectors.search.hierarchy import Hierarchy, Promotion
from connectors.search.lexical import Lexical
from connectors.search.scale_models import (
    GLiNER,
    ProfileReranker,
    ProfileSettings,
    ScaleEncoder,
    Vectors,
)
from core.retrieval.annotations import parse_dates
from core.retrieval.benchmark import IndexBuild, Ranker
from core.retrieval.corpus import Document, Offsets, Unit, unitize
from core.retrieval.routing import RoutingCard, card_aliases, evidence_by_source, promote_cards
from core.retrieval.scale import (
    Cohort,
    ScaleMeasurements,
    evaluate,
    resource_metrics,
    retrieval_quality,
    summarize,
)
from core.retrieval.scoring import Hit, reciprocal_rank

LOG = logging.getLogger(__name__)


def top_hits(matrix: Vectors, vector: Vectors, limit: int = 256) -> list[Hit]:
    scores = matrix @ vector
    if len(scores) > limit:
        threshold = np.partition(scores, len(scores) - limit)[len(scores) - limit]
        above = np.flatnonzero(scores > threshold)
        ties = np.flatnonzero(scores == threshold)[: limit - len(above)]
        ids = np.concatenate((above, ties))
    else:
        ids = np.arange(len(scores))
    return [
        Hit(int(index), float(scores[index]))
        for index in sorted(ids, key=lambda item: (-scores[item], item))
    ]


def build_matrix(
    texts: Sequence[str], encoder: ScaleEncoder, path: Path
) -> tuple[Vectors, IndexBuild]:
    start, cpu = perf_counter(), process_time()
    matrix = open_memmap(path, mode="w+", dtype=np.float32, shape=(len(texts), encoder.width))
    for left in range(0, len(texts), 128):
        matrix[left : left + 128] = encoder.embed(texts[left : left + 128])
    matrix.flush()
    return matrix, IndexBuild(perf_counter() - start, process_time() - cpu, path.stat().st_size)


type UnitKey = tuple[str, str, int, int]


@dataclass
class ReusedVectors:
    """Passage vectors from a smaller nested tier, and the build cost they carry."""

    vectors: dict[UnitKey, Vectors] = field(default_factory=dict)
    build: IndexBuild = field(default_factory=lambda: IndexBuild(0, 0, 0))


def build_reusing(
    units: Sequence[Unit], encoder: ScaleEncoder, path: Path, reused: ReusedVectors
) -> tuple[Vectors, IndexBuild]:
    """Embed only passages not seen in a smaller tier. The build cost includes the cost of
    the reused passages, so it stands for building this tier's index from scratch."""
    start, cpu = perf_counter(), process_time()
    keys = [(unit.source_id, unit.version, unit.start, unit.end) for unit in units]
    matrix = open_memmap(path, mode="w+", dtype=np.float32, shape=(len(units), encoder.width))
    missing = []
    for row, key in enumerate(keys):
        if key in reused.vectors:
            matrix[row] = reused.vectors[key]
        else:
            missing.append(row)
    for left in range(0, len(missing), 128):
        rows = missing[left : left + 128]
        matrix[rows] = encoder.embed([units[row].index_text for row in rows])
    matrix.flush()
    total = IndexBuild(
        reused.build.elapsed + perf_counter() - start, reused.build.cpu + process_time() - cpu, 0
    )
    reused.vectors = {key: np.array(matrix[row]) for row, key in enumerate(keys)}
    reused.build = total
    return matrix, IndexBuild(total.elapsed, total.cpu, path.stat().st_size)


def field_card(doc: Document, fields: GLiNER, gist: str = "") -> RoutingCard:
    """A routing card from GLiNER fields and parsed dates; the gist is optional."""
    text = _card_text(doc)
    found = fields.extract(text)
    metadata = (
        doc.source,
        *sorted(parse_dates(text[:3500])),
        *(item.text for item in found if item.label in {"date", "project"}),
    )
    people = {item.text for item in found if item.label in {"person", "company"}}
    return RoutingCard(doc.id, doc.version, doc.title, metadata, gist, tuple(sorted(people)))


@dataclass(frozen=True)
class ReferenceModels:
    encoders: dict[str, ScaleEncoder]
    reranker: ProfileReranker
    rerank_settings: ProfileSettings
    fields: GLiNER
    gist: LocalChat
    gist_workers: int


_GIST_CHUNK = 256


def _card_text(doc: Document) -> str:
    return doc.title + "\n" + doc.text


@dataclass(frozen=True)
class Tier:
    label: str
    tokens: int
    docs: list[Document]


@dataclass(frozen=True)
class Variant:
    name: str
    rank: Ranker
    build: IndexBuild


class ReferenceSearch:
    def __init__(
        self,
        models: ReferenceModels,
        offsets: Offsets,
        checkpoint: Callable[[str, RoutingCard], None],
    ) -> None:
        self.models = models
        self.offsets = offsets
        self.checkpoint = checkpoint
        self.cards: dict[tuple[str, str], RoutingCard] = {}
        self.card_costs: dict[tuple[str, str], IndexBuild] = {}

    def routing_cards(
        self, docs: Sequence[Document], grouped: dict[str, list[int]]
    ) -> tuple[list[RoutingCard], IndexBuild]:
        pending = [
            doc for doc in docs if doc.id in grouped and (doc.id, doc.version) not in self.cards
        ]
        for left in range(0, len(pending), _GIST_CHUNK):
            self._build_cards(pending[left : left + _GIST_CHUNK])
        cards = [self.cards[(doc.id, doc.version)] for doc in docs if doc.id in grouped]
        build = IndexBuild(0, 0, 0)
        for card in cards:
            build += self.card_costs[(card.source_id, card.version)]
        return cards, build

    def _build_cards(self, chunk: Sequence[Document]) -> None:
        started = perf_counter()
        with ThreadPoolExecutor(self.models.gist_workers) as pool:
            gists = list(pool.map(lambda doc: self.models.gist.gist(_card_text(doc)), chunk))
        # Parallel gists have no per-card wall time; each card carries an equal share.
        gist_share = (perf_counter() - started) / len(chunk)
        for doc, gist in zip(chunk, gists, strict=True):
            start, cpu = perf_counter(), process_time()
            key = (doc.id, doc.version)
            self.cards[key] = field_card(doc, self.models.fields, gist)
            self.checkpoint("cards", self.cards[key])
            self.card_costs[key] = IndexBuild(
                perf_counter() - start + gist_share, process_time() - cpu, 0
            )

    def measure_tier(
        self, tier: Tier, cohort: Cohort, folder: Path, panel_ids: frozenset[str]
    ) -> Iterator[tuple[dict[str, object], ScaleMeasurements]]:
        folder.mkdir(parents=True, exist_ok=False)
        sources = {doc.id: doc for doc in tier.docs}
        units = unitize(tier.docs, self.offsets)
        grouped = evidence_by_source(units)
        start, cpu = perf_counter(), process_time()
        lexical = Lexical(units, folder / "bm25")
        original_build = IndexBuild(perf_counter() - start, process_time() - cpu, lexical.bytes)
        original = evaluate(cohort.holdout, units, sources, lexical.rank, panel_ids)

        def result(variant: Variant, measured: ScaleMeasurements) -> dict[str, object]:
            summaries = summarize(measured, cohort.holdout, SEED, original)
            return {
                "cohort": tier.label,
                "corpus_tokens": tier.tokens,
                "documents": len(tier.docs),
                "variant": variant.name,
                "metrics": summaries["all"],
                "slices": summaries,
                "audit": dict(measured.audit),
                "per_query": measured.metrics,
                "resources": resource_metrics(
                    measured, variant.build, tier.tokens, USD_PER_CPU_SECOND
                ),
                "teacher_candidates": {
                    qid: [
                        {
                            "source_id": unit.source_id,
                            "version": unit.version,
                            "start": unit.start,
                            "end": unit.end,
                            "evidence": unit.evidence,
                        }
                        for unit in [units[hit.index] for hit in hits[:24]]
                    ]
                    for qid, hits in measured.candidates.items()
                },
            }

        yield result(Variant("BM25", lexical.rank, original_build), original), original
        winning = None
        original_dense: tuple[Vectors, ScaleEncoder, Variant] | None = None
        texts = [unit.index_text for unit in units]
        for label, encoder in self.models.encoders.items():
            LOG.info("%s: building %s dense index", tier.label, label)
            vectors, build = build_matrix(texts, encoder, folder / f"{label}.npy")

            def dense(
                query: str, matrix: Vectors = vectors, model: ScaleEncoder = encoder
            ) -> list[Hit]:
                return top_hits(matrix, model.embed([query], query=True)[0])

            def hybrid(query: str, find_dense: Ranker = dense) -> list[Hit]:
                return reciprocal_rank(lexical.rank(query), find_dense(query))

            dense_variant = Variant(f"dense / {label}", dense, build)
            hybrid_variant = Variant(f"hybrid / {label}", hybrid, build + original_build)
            development = [
                retrieval_quality(q, hybrid(q.text), units).get("recall8k", 0.0)
                for q in cohort.exposed
                if q.gold
            ]
            value = sum(development) / max(1, len(development))
            if winning is None or value > winning[0]:
                winning = (value, label, vectors, encoder, hybrid_variant)
            if label == "bge-micro":
                original_dense = (vectors, encoder, hybrid_variant)
            for variant in (dense_variant, hybrid_variant):
                measured = evaluate(cohort.holdout, units, sources, variant.rank, panel_ids)
                yield result(variant, measured), measured

        if winning is None or original_dense is None:
            raise ValueError(
                "The reference comparison requires the pilot encoder and a selected encoder"
            )
        _, label, vectors, encoder, hybrid_variant = winning
        legacy_matrix, legacy_encoder, prior = original_dense
        start, cpu = perf_counter(), process_time()
        legacy = Hierarchy(legacy_matrix, SEED)
        legacy_build = prior.build + IndexBuild(
            perf_counter() - start, process_time() - cpu, legacy.bytes
        )
        legacy_rank = Variant(
            "original clustering baseline",
            lambda query: legacy.expand(
                prior.rank(query), legacy_encoder.embed([query], query=True)[0]
            ),
            legacy_build,
        )
        measured = evaluate(cohort.holdout, units, sources, legacy_rank.rank, panel_ids)
        yield result(legacy_rank, measured), measured

        def rerank(query: str) -> list[Hit]:
            return self.models.reranker.score(
                query, hybrid_variant.rank(query), units, self.models.rerank_settings
            )[0]

        cross = Variant(f"rerank top-50 / {label}", rerank, hybrid_variant.build)
        measured = evaluate(cohort.holdout, units, sources, cross.rank, panel_ids)
        yield result(cross, measured), measured

        cards, build_cards = self.routing_cards(tier.docs, grouped)
        aliases = card_aliases(cards)
        trained = None
        for name, gist, entities in (
            ("routing cards", True, True),
            ("without gists", False, True),
            ("unresolved entities", True, False),
        ):
            card_text = [card.text(aliases, gist, entities) for card in cards]
            card_matrix, dense_cost = build_matrix(
                card_text, encoder, folder / f"{name.replace(' ', '-')}.npy"
            )
            start, cpu = perf_counter(), process_time()
            hierarchy = Hierarchy(card_matrix, SEED)
            build = (
                hybrid_variant.build
                + build_cards
                + dense_cost
                + IndexBuild(perf_counter() - start, process_time() - cpu, hierarchy.bytes)
            )

            def route(query: str, navigation: Hierarchy = hierarchy) -> list[Hit]:
                vector = encoder.embed([query], query=True)[0]
                routed = navigation.expand([], vector)

                def score(ids: list[int]) -> list[Hit]:
                    return [
                        Hit(ids[hit.index], hit.score) for hit in top_hits(vectors[ids], vector)
                    ]

                return promote_cards(
                    hybrid_variant.rank(query), routed, cards, units, grouped, score
                )

            if name == "routing cards":
                trained = Promotion(
                    [(question, route(question.text)) for question in cohort.exposed], units, SEED
                )
                heuristic = Variant("routing cards / heuristic", route, build)
                measured = evaluate(cohort.holdout, units, sources, heuristic.rank, panel_ids)
                yield result(heuristic, measured), measured
            if trained is None:
                raise ValueError("Reference hierarchy promotion was not trained")

            def learned(
                query: str, model: Promotion = trained, router: Ranker = route
            ) -> list[Hit]:
                return model.rank(query, router(query), units)

            variant = Variant(f"{name} / LambdaMART", learned, build)
            measured = evaluate(cohort.holdout, units, sources, variant.rank, panel_ids)
            row = result(variant, measured)
            row["matched_flat_ablation"] = hybrid_variant.name
            row["promotion_training_examples"] = trained.examples
            row["card_sources"] = len(cards)
            yield row, measured
