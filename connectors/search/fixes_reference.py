import json
import logging
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter, process_time
from typing import cast

import numpy as np
from tokenizers import Tokenizer

from config.scale_sources import QWEN_EMBED
from config.sources import ENCODER, RERANKER, SEED, USD_PER_CPU_SECOND
from connectors.corpus.baseline import Baseline, QuestionSets, baseline_cards, select_documents
from connectors.corpus.releases import fetch
from connectors.corpus.scale_inputs import scale_license
from connectors.search.dense_probe import FAILURES, dense_probes
from connectors.search.flat_ranker import DocumentFacts, FlatRanker
from connectors.search.hierarchy import Hierarchy, Promotion
from connectors.search.lexical import Lexical
from connectors.search.scale_models import ProfileReranker, ProfileSettings, ScaleEncoder, Vectors
from connectors.search.scale_reference import ReusedVectors, build_matrix, build_reusing, top_hits
from core.retrieval.benchmark import IndexBuild, Ranker
from core.retrieval.corpus import Document, Question, Unit, unitize
from core.retrieval.overlap import overlap_thirds
from core.retrieval.routing import RoutingCard, evidence_by_source, promote_cards
from core.retrieval.scale import (
    Cohort,
    ScaleMeasurements,
    evaluate,
    paired_difference,
    reranker_rule,
    resource_metrics,
    retrieval_quality,
    summarize,
)
from core.retrieval.scoring import Hit, best_passages, reciprocal_rank

LOG = logging.getLogger(__name__)
TIERS = ("10M", "20M")
# A 256-token passage, its title and a typical query fit within 320 tokens (RFC-0003 §4).
BEST_PASSAGE = ProfileSettings(cap=320, batch=20, bucket=True, threads=16)
BEST_PASSAGE_DOCUMENTS = 20


@dataclass(frozen=True)
class Variant:
    name: str
    rank: Ranker
    build: IndexBuild


class TierSuite:
    def __init__(
        self,
        tier: str,
        tokens: int,
        docs: list[Document],
        cards: Mapping[str, RoutingCard],
        offsets: Callable[[str], list[tuple[int, int]]],
        folder: Path,
        reused: dict[str, ReusedVectors],
    ) -> None:
        folder.mkdir(parents=True, exist_ok=False)
        self.tier, self.tokens, self.folder, self.reused = tier, tokens, folder, reused
        self.sources = {doc.id: doc for doc in docs}
        self.offsets = offsets
        self.units = unitize(docs, offsets)
        self.grouped = evidence_by_source(self.units)
        start, cpu = perf_counter(), process_time()
        self.lexical = Lexical(self.units, folder / "bm25")
        self.lexical_build = IndexBuild(
            perf_counter() - start, process_time() - cpu, self.lexical.bytes
        )
        self.cards = [cards[doc.id] for doc in docs if doc.id in cards]
        self.facts = DocumentFacts.from_cards(
            {card.source_id: card for card in self.cards}, {doc.id: doc.source for doc in docs}
        )

    def dense(self, label: str, encoder: ScaleEncoder) -> tuple[Vectors, IndexBuild, Ranker]:
        LOG.info("%s: building %s dense index", self.tier, label)
        reused = self.reused.setdefault(label, ReusedVectors())
        matrix, build = build_reusing(self.units, encoder, self.folder / f"{label}.npy", reused)

        def rank(query: str) -> list[Hit]:
            return top_hits(matrix, encoder.embed([query], query=True)[0])

        return matrix, build, rank

    def hybrid(self, dense: Ranker) -> Ranker:
        return lambda query: reciprocal_rank(self.lexical.rank(query), dense(query))

    def cards_variant(
        self,
        exposed: Sequence[Question],
        hybrid: Ranker,
        vectors: Vectors,
        encoder: ScaleEncoder,
        build: IndexBuild,
    ) -> Variant:
        """Routing cards with fields only: no gist and no entity resolution (FR-4)."""
        texts = [card.text({}, include_gist=False, resolve_entities=False) for card in self.cards]
        card_matrix, card_build = build_matrix(
            texts, encoder, self.folder / "fields-only-cards.npy"
        )
        start, cpu = perf_counter(), process_time()
        hierarchy = Hierarchy(card_matrix, SEED)
        total = (
            build
            + card_build
            + IndexBuild(perf_counter() - start, process_time() - cpu, hierarchy.bytes)
        )

        def route(query: str) -> list[Hit]:
            vector = encoder.embed([query], query=True)[0]

            def score(ids: list[int]) -> list[Hit]:
                return [Hit(ids[hit.index], hit.score) for hit in top_hits(vectors[ids], vector)]

            return promote_cards(
                hybrid(query),
                hierarchy.expand([], vector),
                self.cards,
                self.units,
                self.grouped,
                score,
            )

        trained = Promotion([(q, route(q.text)) for q in exposed], self.units, SEED)
        return Variant(
            "routing cards, fields only / LambdaMART",
            lambda query: trained.rank(query, route(query), self.units),
            total,
        )


def _rerank(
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


@dataclass(frozen=True)
class FixesModels:
    small: ScaleEncoder
    large: ScaleEncoder
    reranker: ProfileReranker
    baseline_rerank: ProfileSettings
    small_with_cap: Callable[[int], ScaleEncoder]


class TierRun:
    """Runs every variant of one tier on both question sets and yields one row per cell."""

    def __init__(self, suite: TierSuite, sets: QuestionSets) -> None:
        self.suite, self.sets = suite, sets
        self.bm25: dict[str, ScaleMeasurements] = {}

    def _measure(self, variant: Variant) -> Iterator[dict[str, object]]:
        suite = self.suite
        measured = {}
        for name, questions in (
            ("original", self.sets.original),
            ("paraphrased", self.sets.paraphrased),
        ):
            measured[name] = evaluate(questions, suite.units, suite.sources, variant.rank)
            baseline = self.bm25.get(name, measured[name])
            summaries = summarize(measured[name], questions, SEED, baseline, self.sets.thirds[name])
            row: dict[str, object] = {
                "cohort": f"{suite.tier} / {name}",
                "tier": suite.tier,
                "question_set": name,
                "corpus_tokens": suite.tokens,
                "documents": len(suite.sources),
                "variant": variant.name,
                "metrics": summaries["all"],
                "slices": summaries,
                "audit": dict(measured[name].audit),
                "per_query": measured[name].metrics,
                "resources": resource_metrics(
                    measured[name], variant.build, suite.tokens, USD_PER_CPU_SECOND
                ),
            }
            if name == "paraphrased":
                row["paraphrase_minus_original"] = {
                    metric: paired_difference(
                        {k: v[metric] for k, v in measured[name].metrics.items() if metric in v},
                        {
                            k: v[metric]
                            for k, v in measured["original"].metrics.items()
                            if metric in v
                        },
                        SEED,
                    )
                    for metric in ("recall8k", "ndcg10")
                }
            yield row
        self.last = measured

    def attempt(self, name: str, make: Callable[[], Variant]) -> Iterator[dict[str, object]]:
        try:
            variant = make()
            yield from self._measure(variant)
        except FAILURES as error:
            LOG.exception("%s: %s failed", self.suite.tier, name)
            self.last = {}
            for question_set in ("original", "paraphrased"):
                yield {
                    "cohort": f"{self.suite.tier} / {question_set}",
                    "tier": self.suite.tier,
                    "question_set": question_set,
                    "variant": name,
                    "failed": f"{type(error).__name__}: {error}",
                }

    def rows(self, models: FixesModels, rules: dict[str, object]) -> Iterator[dict[str, object]]:
        suite = self.suite
        yield from self._measure(Variant("BM25", suite.lexical.rank, suite.lexical_build))
        self.bm25 = self.last
        small_matrix, small_build, small_dense = suite.dense("bge-micro", models.small)
        hybrids: dict[str, tuple[Ranker, IndexBuild]] = {
            "bge-micro": (suite.hybrid(small_dense), small_build + suite.lexical_build)
        }
        yield from self.attempt(
            "dense / bge-micro", lambda: Variant("dense / bge-micro", small_dense, small_build)
        )
        if suite.tier == "10M" and "original" in self.last:
            yield from dense_probes(
                list(suite.sources.values()),
                suite.offsets,
                self.sets.original,
                self.last["original"],
                self.sets.thirds["original"],
                models.small_with_cap,
                suite.folder,
                suite.tokens,
            )
        yield from self.attempt(
            "hybrid / bge-micro", lambda: Variant("hybrid / bge-micro", *hybrids["bge-micro"])
        )

        def large() -> Variant:
            _, build, dense = suite.dense("qwen3-0.6b", models.large)
            hybrids["qwen3-0.6b"] = (suite.hybrid(dense), build + suite.lexical_build)
            return Variant("dense / qwen3-0.6b", dense, build)

        yield from self.attempt("dense / qwen3-0.6b", large)
        if "qwen3-0.6b" in hybrids:
            yield from self.attempt(
                "hybrid / qwen3-0.6b",
                lambda: Variant("hybrid / qwen3-0.6b", *hybrids["qwen3-0.6b"]),
            )
        label = max(hybrids, key=lambda key: self._development(hybrids[key][0]))
        source, source_build = hybrids[label]
        source_measured = evaluate(self.sets.original, suite.units, suite.sources, source)
        yield from self.attempt(
            f"rerank top-50 / {label}, RFC-0002 setting",
            lambda: Variant(
                f"rerank top-50 / {label}, RFC-0002 setting",
                _rerank(models.reranker, models.baseline_rerank, source, suite.units, False),
                source_build,
            ),
        )
        corrected = f"rerank best passage top-20 / {label}"
        yield from self.attempt(
            corrected,
            lambda: Variant(
                corrected,
                _rerank(models.reranker, BEST_PASSAGE, source, suite.units, True),
                source_build,
            ),
        )
        if "original" in self.last:
            rules[suite.tier] = {"input": f"hybrid / {label}"} | reranker_rule(
                self.last["original"], source_measured, SEED
            )

        def small_scores(query: str, ids: Sequence[int]) -> list[float]:
            vector = models.small.embed([query], query=True)[0]
            return [float(value) for value in np.asarray(small_matrix[list(ids)]) @ vector]

        def flat() -> Variant:
            start, cpu = perf_counter(), process_time()
            ranker = FlatRanker(
                Cohort(self.sets.exposed, []),
                suite.lexical.rank,
                small_scores,
                suite.units,
                suite.facts,
                SEED,
            )
            rules[f"{suite.tier} flat training examples"] = ranker.examples
            build = (
                small_build
                + suite.lexical_build
                + IndexBuild(perf_counter() - start, process_time() - cpu, 0)
            )
            return Variant("flat LambdaMART over BM25 top-100", ranker.rank, build)

        yield from self.attempt("flat LambdaMART over BM25 top-100", flat)
        yield from self.attempt(
            "routing cards, fields only / LambdaMART",
            lambda: suite.cards_variant(
                self.sets.exposed,
                hybrids["bge-micro"][0],
                small_matrix,
                models.small,
                hybrids["bge-micro"][1],
            ),
        )

    def _development(self, rank: Ranker) -> float:
        scores = [
            retrieval_quality(q, rank(q.text), self.suite.units).get("recall8k", 0.0)
            for q in self.sets.exposed
            if q.gold
        ]
        return sum(scores) / max(1, len(scores))


def fixes_cpu(
    directory: Path,
    cache: Path,
    document_path: Path,
    baseline: Baseline,
    cohort: Cohort,
    paraphrased: list[Question],
    payload: dict[str, object],
    publish: Callable[[str], None],
) -> None:
    licenses = cast("list[dict[str, str]]", payload["licenses"])
    for release in (ENCODER, QWEN_EMBED, RERANKER):
        licenses.append(scale_license(release, cache))
    threads = 16
    tokenizer_path = fetch(ENCODER, ENCODER.assets[0], cache)
    baseline_results = json.loads((baseline.directory / "results.json").read_text())
    models = FixesModels(
        ScaleEncoder(fetch(ENCODER, ENCODER.assets[1], cache), tokenizer_path, threads, "mean"),
        ScaleEncoder(
            fetch(QWEN_EMBED, QWEN_EMBED.assets[1], cache),
            fetch(QWEN_EMBED, "tokenizer.json", cache),
            threads,
            "last",
        ),
        ProfileReranker(
            fetch(RERANKER, RERANKER.assets[1], cache),
            fetch(RERANKER, RERANKER.assets[0], cache),
            threads,
        ),
        ProfileSettings(**baseline_results["rerank_settings"]),
        lambda cap: ScaleEncoder(
            fetch(ENCODER, ENCODER.assets[1], cache), tokenizer_path, threads, "mean", cap=cap
        ),
    )
    payload["rerank_settings"] = {
        "RFC-0002": asdict(models.baseline_rerank),
        "best passage": asdict(BEST_PASSAGE),
    }
    raw = Tokenizer.from_file(str(tokenizer_path))
    raw.no_padding()
    raw.no_truncation()
    tokens = {
        label: tier["tokens"]
        for label, tier in json.loads((baseline.directory / "tiers.json").read_text()).items()
    }
    docs = select_documents(
        document_path, {key for label in TIERS for key in baseline.tiers[label]}
    )
    cuts, thirds = overlap_thirds(cohort.holdout, paraphrased, docs)
    payload["overlap_cuts"] = list(cuts)
    sets = QuestionSets(cohort.exposed, cohort.holdout, paraphrased, thirds)
    cards = baseline_cards(baseline)
    payload["field_source"] = (
        f"{baseline.directory}/routing-cards.jsonl (gists and entity resolution ignored)"
    )
    rows = cast("list[dict[str, object]]", payload.setdefault("comparisons", []))
    rules = cast("dict[str, object]", payload.setdefault("reranker_rule", {}))
    # 20M contains every 10M document, so its passages reuse the 10M vectors.
    reused: dict[str, ReusedVectors] = {}
    for label in TIERS:
        tier_docs = [docs[key] for key in baseline.tiers[label]]
        LOG.info("Fixes tier %s begins (%s documents)", label, len(tier_docs))
        suite = TierSuite(
            label,
            tokens[label],
            tier_docs,
            cards,
            lambda text: raw.encode(text, add_special_tokens=False).offsets,
            directory / label,
            reused,
        )
        for row in TierRun(suite, sets).rows(models, rules):
            rows.append(row)
            publish(f"fixes: {label} {row['variant']} ({row['question_set']})")
