"""The product-brief track (spec 004): S1-S8, the variants and the controls over one corpus
mode, scored by 2-fold cross-fitting on both wordings."""

import logging
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter, process_time

import numpy as np

from config.sources import SEED
from connectors.search.fixes_reference import TierSuite
from connectors.search.flat_ranker import DenseScores, FlatRanker, dense_scores
from connectors.search.passage_rerank import BEST_PASSAGE, rerank_best_passages
from connectors.search.scale_models import GLiNER, ProfileReranker, ScaleEncoder
from connectors.search.scale_reference import ReusedVectors, top_hits
from core.retrieval.benchmark import IndexBuild
from core.retrieval.codenames import CodenameBook
from core.retrieval.corpus import Document, Offsets, Question, Unit
from core.retrieval.product_brief import (
    PackageQuestion,
    Returned,
    Wording,
    false_confidence_threshold,
    folds,
)
from core.retrieval.product_match import ProductMatch
from core.retrieval.routing import RoutingCard
from core.retrieval.scale import Cohort, audit_hits, persona_groups
from core.retrieval.scoring import Hit

LOG = logging.getLogger(__name__)
type Ranker = Callable[[str], list[Hit]]
type Trainer = Callable[[list[Question]], tuple[Ranker, IndexBuild]]
# Results kept per question: twice the largest budget, enough for the failure categories.
KEEP_TOKENS = 16_000
FAILURES = (ValueError, RuntimeError, OSError, MemoryError)


@dataclass(frozen=True)
class ProductModels:
    encoder: ScaleEncoder
    qwen: ScaleEncoder
    reranker: ProfileReranker
    fields: GLiNER


@dataclass(frozen=True)
class Mode:
    """One corpus: the package alone, or the package added to the 10M tier."""

    name: str
    documents: list[Document]
    units: list[Unit]
    # The same units under each document-context rule, keyed by variant.
    framed: dict[str, list[Unit]]
    windows: list[Unit]
    cards: dict[str, RoutingCard]
    tokens: int
    reused: dict[str, ReusedVectors] = field(default_factory=dict)


@dataclass(frozen=True)
class Names:
    """What ingestion learned about product names: the codename book, the hand-written
    control and the product-match feature."""

    book: CodenameBook
    hand: CodenameBook
    matcher: ProductMatch


# File types the selective S7 embeds: notes, decks, chat, email and plain text.
SELECTIVE_TYPES = (".md", ".pptx", ".json", ".eml", ".txt")
_PACKAGE_TYPES = (".docx", ".xlsx", ".csv", ".pdf", *SELECTIVE_TYPES)


def embedded(unit: Unit) -> bool:
    """Whether the selective S7 gives a unit a dense vector. Haystack units are not package
    files and keep theirs, so the comparison is about the package's own files."""
    return unit.source_id.endswith(SELECTIVE_TYPES) or not unit.source_id.endswith(_PACKAGE_TYPES)


@dataclass(frozen=True)
class System:
    name: str
    train: Trainer
    units: Sequence[Unit]


@dataclass
class Answer:
    hits: list[Hit]
    wall_ms: float
    cpu_s: float
    threshold: float
    fold: str


@dataclass
class SystemRun:
    system: str
    wording: Wording
    answers: dict[str, Answer] = field(default_factory=dict)
    build: IndexBuild = field(default_factory=lambda: IndexBuild(0, 0, 0))
    audit: Counter[str] = field(default_factory=Counter)

    def returned(self, qid: str, units: Sequence[Unit]) -> list[Returned]:
        kept: list[Returned] = []
        used = 0.0
        for hit in self.answers[qid].hits:
            unit = units[hit.index]
            used += unit.tokens
            if used > KEEP_TOKENS and kept:
                break
            kept.append(Returned(unit.source_id, unit.evidence, hit.score, unit.tokens))
        return kept


def training_questions(questions: Sequence[PackageQuestion]) -> list[Question]:
    """Both wordings of each answerable question; its gold documents are every evidence file."""
    return [
        Question(
            f"{q.id}/{wording}",
            q.wording(wording),
            q.category,
            frozenset(file for item in q.evidence for file in item.files),
        )
        for q in questions
        if q.answerable
        for wording in ("question", "question_paraphrase")
    ]


def systems(
    mode: Mode,
    models: ProductModels,
    names: Names,
    folder: Path,
    offsets: Offsets,
) -> Iterator[System]:
    reused = dict(mode.reused)
    # The suite below records every vector it builds by span; the context units share those
    # spans with different text, so they may reuse only the 10M tier's vectors.
    tier_only = {
        label: ReusedVectors(dict(item.vectors), item.build) for label, item in mode.reused.items()
    }
    args = (mode.name, mode.tokens, mode.documents, mode.cards, offsets)
    suite = TierSuite(*args, folder / "table-aware", reused, mode.units)
    lexical, units = suite.lexical.rank, suite.units

    def fixed(rank: Ranker, build: IndexBuild) -> Trainer:
        return lambda _training: (rank, build)

    yield System("S1 BM25", fixed(lexical, suite.lexical_build), units)
    matrix, dense_build, dense = suite.dense("bge-micro", models.encoder)
    hybrid, both = suite.hybrid(dense), dense_build + suite.lexical_build
    yield System("S2 hybrid, bge-micro", fixed(hybrid, both), units)
    scores = dense_scores(models.encoder, matrix)

    def flat(training: list[Question]) -> tuple[Ranker, IndexBuild]:
        cohort = Cohort(training, [])
        return FlatRanker(cohort, lexical, scores, units, suite.facts, SEED).rank, both

    yield System("S3 BM25 + flat LambdaMART", flat, units)
    reranked = rerank_best_passages(models.reranker, BEST_PASSAGE, hybrid, units, True)
    yield System("S4 hybrid + best-passage reranker", fixed(reranked, both), units)

    def cards(training: list[Question]) -> tuple[Ranker, IndexBuild]:
        variant = suite.cards_variant(training, hybrid, matrix, models.encoder, both)
        return variant.rank, variant.build

    yield System("S5 routing cards, fields only + LambdaMART", cards, units)
    expand = names.book.expand
    yield System(
        "S6 BM25 + codename expansion",
        fixed(lambda query: lexical(expand(query)), suite.lexical_build),
        units,
    )
    qwen_matrix, qwen_build, qwen = suite.dense("qwen3-0.6b", models.qwen)
    yield System(
        "S7 hybrid, Qwen3-0.6B (384 dimensions)",
        fixed(suite.hybrid(qwen), qwen_build + suite.lexical_build),
        units,
    )
    with_qwen = qwen_build + suite.lexical_build
    yield System(
        "S8 S6 + S7 (codename-expanded hybrid)",
        fixed(lambda query: suite.hybrid(qwen)(expand(query)), with_qwen),
        units,
    )
    yield System("S3 + product match", _matched(suite, scores, names.matcher, both), units)

    # As if only these units had been embedded: search their vectors alone.
    kept = np.flatnonzero([embedded(unit) for unit in units])
    subset = np.asarray(qwen_matrix)[kept]

    def selective(query: str) -> list[Hit]:
        found = top_hits(subset, models.qwen.embed([query], query=True)[0])
        return [Hit(int(kept[hit.index]), hit.score) for hit in found]

    yield System(
        "S7, notes, decks and chat only",
        fixed(suite.hybrid(selective), with_qwen),
        units,
    )
    for variant, framed in mode.framed.items():
        slug = variant.replace(" ", "-")
        context = TierSuite(
            *args, folder / slug, same_text_vectors(tier_only, mode.units, framed), framed
        )
        yield from _context_systems(context, f"{variant} context", models, names, expand)
    windows = TierSuite(*args, folder / "windows", {}, mode.windows)
    yield System(
        "control: BM25, 256-token windows",
        fixed(windows.lexical.rank, windows.lexical_build),
        windows.units,
    )
    yield System(
        "control: S6, hand-written dictionary (upper bound)",
        fixed(lambda query: lexical(names.hand.expand(query)), suite.lexical_build),
        units,
    )


def same_text_vectors(
    reused: dict[str, ReusedVectors], plain: Sequence[Unit], framed: Sequence[Unit]
) -> dict[str, ReusedVectors]:
    """Vectors only for spans whose index text the context left unchanged."""
    same = {
        (a.source_id, a.version, a.start, a.end)
        for a, b in zip(plain, framed, strict=True)
        if a.index_text == b.index_text
    }
    return {
        label: ReusedVectors({k: v for k, v in item.vectors.items() if k in same}, item.build)
        for label, item in reused.items()
    }


def _context_systems(
    suite: TierSuite,
    label: str,
    models: ProductModels,
    names: Names,
    expand: Callable[[str], str],
) -> Iterator[System]:
    """S8 and S3 + product match over one document-context variant's units."""
    _, qwen_build, qwen = suite.dense("qwen3-0.6b", models.qwen)
    hybrid = suite.hybrid(qwen)
    yield System(
        f"S8 with {label}",
        lambda _training: (
            lambda query: hybrid(expand(query)),
            qwen_build + suite.lexical_build,
        ),
        suite.units,
    )
    matrix, build, _ = suite.dense("bge-micro", models.encoder)
    scores = dense_scores(models.encoder, matrix)
    trainer = _matched(suite, scores, names.matcher, build + suite.lexical_build)
    yield System(f"S3 + product match, with {label}", trainer, suite.units)


def _matched(
    suite: TierSuite, scores: DenseScores, matcher: ProductMatch, build: IndexBuild
) -> Trainer:
    """S3 with the product-match feature, read from each unit's file name and index text."""

    def train(training: list[Question]) -> tuple[Ranker, IndexBuild]:
        ranker = FlatRanker(
            Cohort(training, []),
            suite.lexical.rank,
            scores,
            suite.units,
            suite.facts,
            SEED,
            lambda query, unit: matcher.score(query, f"{unit.source_id}\n{unit.index_text}"),
        )
        return ranker.rank, build

    return train


def run_system(
    system: System,
    questions: Sequence[PackageQuestion],
    wording: Wording,
    docs: dict[str, Document],
) -> SystemRun:
    """Cross-fitting: fit on one fold, set its threshold there, score the other, then swap."""
    run = SystemRun(system.name, wording)
    groups = persona_groups(docs)
    audited: set[int] = set()
    odd, even = folds(questions)
    for label, scored, tuning in (("odd", odd, even), ("even", even, odd)):
        rank, build = system.train(training_questions(tuning))
        run.build = build
        tops = [
            hits[0].score for q in tuning if q.answerable and (hits := rank(q.wording(wording)))
        ]
        threshold = false_confidence_threshold(tops)
        for q in scored:
            begin, cpu = perf_counter(), process_time()
            hits = rank(q.wording(wording))
            elapsed, used = (perf_counter() - begin) * 1000, process_time() - cpu
            run.answers[q.id] = Answer(hits, elapsed, used, threshold, label)
            audit_hits(hits, system.units, docs, groups, audited, run.audit)
    return run


def latency(run: SystemRun) -> dict[str, float]:
    times = np.asarray([answer.wall_ms for answer in run.answers.values()], dtype=np.float64)
    return {"p50_ms": float(np.percentile(times, 50)), "p95_ms": float(np.percentile(times, 95))}
