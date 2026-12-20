"""The five frozen systems over one domain (spec 005 FR-4, FR-8, NFR-1).

Units are built once per context rule: S1 and C1 index the text alone, S1t and S7t add the
title, and S8t adds the local aliases' full names too. Qwen vectors are built on whatever device
the encoder runs on and saved with a hash of each unit's index text, so a CPU host reuses the
GPU host's vectors only for units whose text is unchanged (eval E17).
"""

import json
import logging
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np

from config.confirmation import BUDGETS, PRIMARY_BUDGET, WINDOW_TOKENS
from connectors.corpus.domain_sources import Domain
from connectors.corpus.grading import pool
from connectors.search.fixes_reference import TierSuite
from connectors.search.product_track import same_text_vectors
from connectors.search.scale_models import ScaleEncoder
from connectors.search.scale_reference import ReusedVectors, UnitKey
from core.retrieval.aliases import AliasGraph, alias_graph
from core.retrieval.context import no_frame, title_frame
from core.retrieval.corpus import Offsets, Unit, indexed, table_units, unitize
from core.retrieval.domain_scoring import DomainQuestion, scored
from core.retrieval.product_brief import Returned, score_question, within_budget
from core.retrieval.scale import audit_hits, persona_groups
from core.retrieval.scoring import Hit

LOG = logging.getLogger(__name__)
QWEN = "qwen3-0.6b"
type Ranker = Callable[[str], list[Hit]]


@dataclass(frozen=True)
class Built:
    name: str
    rank: Ranker
    units: list[Unit]


def unit_key(unit: Unit) -> UnitKey:
    return (unit.source_id, unit.version, unit.start, unit.end)


def _text_hash(unit: Unit) -> str:
    return sha256(unit.index_text.encode()).hexdigest()


def save_vectors(folder: Path, units: Sequence[Unit], matrix: np.ndarray) -> None:
    """Vectors with each unit's span and index-text hash, for another host to reuse."""
    np.save(folder / "vectors.npy", np.asarray(matrix, dtype=np.float32))
    keys = [[*unit_key(unit), _text_hash(unit)] for unit in units]
    (folder / "vectors-keys.json").write_text(json.dumps(keys))


def saved_vectors(folder: Path, units: Sequence[Unit]) -> ReusedVectors:
    """The saved vectors of units whose span and index text are both unchanged."""
    if not (folder / "vectors.npy").is_file():
        return ReusedVectors()
    matrix = np.load(folder / "vectors.npy")
    wanted = {(*unit_key(unit), _text_hash(unit)) for unit in units}
    found = {}
    for row, item in enumerate(json.loads((folder / "vectors-keys.json").read_text())):
        source, version, start, end, digest = item
        if (source, version, start, end, digest) in wanted:
            found[(source, version, start, end)] = matrix[row]
    return ReusedVectors(found)


def aliased(units: Sequence[Unit], graph: AliasGraph) -> list[Unit]:
    """Units whose text uses a local alias get the alias's full name in their index text."""
    return [
        replace(unit, index_text=indexed(unit.index_text, " ; ".join(names)))
        if (names := graph.local_names(unit.source_id, unit.evidence))
        else unit
        for unit in units
    ]


def _suite(
    domain: Domain,
    folder: Path,
    units: list[Unit],
    offsets: Offsets,
    label: str,
    reused: dict[str, ReusedVectors],
) -> TierSuite:
    tokens = sum(unit.tokens for unit in units)
    return TierSuite(
        domain.name, tokens, domain.documents, {}, offsets, folder / label, reused, units
    )


def _dense(
    suite: TierSuite, encoder: ScaleEncoder, folder: Path, costs: dict[str, float]
) -> Ranker:
    """Qwen search over the suite's units; costs gets the seconds spent embedding here (not
    counting reused vectors) and the units' tokens, for USD per 1M indexed tokens."""
    begin = perf_counter()
    matrix, _, rank = suite.dense(QWEN, encoder)
    costs[f"{folder.name}_seconds"] = perf_counter() - begin
    costs[f"{folder.name}_tokens"] = float(sum(unit.tokens for unit in suite.units))
    save_vectors(folder, suite.units, matrix)
    return rank


@dataclass(frozen=True)
class _Place:
    """Where a domain's suites are built and what builds their vectors."""

    domain: Domain
    folder: Path
    source: Path
    offsets: Offsets
    encoder: ScaleEncoder
    costs: dict[str, float]


def _with_aliases(
    place: _Place,
    base: list[Unit],
    base_vectors: dict[str, ReusedVectors],
    graph: AliasGraph,
    name: str,
) -> tuple[TierSuite, Ranker]:
    """The alias graph over base units (S8 over S1's, S8t over S7t's): units whose text the
    local aliases left unchanged reuse base_vectors; the rest are embedded or read back."""
    units = aliased(base, graph)
    unchanged = same_text_vectors(base_vectors, base, units).get(QWEN) if base_vectors else None
    saved = saved_vectors(place.source / name, units)
    merged = {QWEN: ReusedVectors({**(unchanged.vectors if unchanged else {}), **saved.vectors})}
    suite = _suite(place.domain, place.folder, units, place.offsets, name, merged)
    return suite, _dense(suite, place.encoder, place.folder / name, place.costs)


def build_systems(
    domain: Domain,
    encoder: ScaleEncoder,
    offsets: Offsets,
    folder: Path,
    graph: AliasGraph,
    vectors_from: Path | None = None,
    costs: dict[str, float] | None = None,
    meaning_only: bool = False,
) -> list[Built]:
    """vectors_from is a finished run folder (the GPU host's) whose vectors are reused.
    meaning_only adds Qwen's dense ranking alone, for the blind-question pools (FR-7)."""
    costs = {} if costs is None else costs
    source = vectors_from or folder
    plain = table_units(domain.documents, domain.blocks, offsets, frame=no_frame)
    titled = table_units(domain.documents, domain.blocks, offsets, frame=title_frame)
    windows = unitize(domain.documents, offsets, size=WINDOW_TOKENS, frame=no_frame)
    s1 = _suite(domain, folder, plain, offsets, "s1", {})
    title_vectors = {QWEN: saved_vectors(source / "s7t", titled)}
    s7 = _suite(domain, folder, titled, offsets, "s7t", title_vectors)
    s7_dense = _dense(s7, encoder, folder / "s7t", costs)
    place = _Place(domain, folder, source, offsets, encoder, costs)
    s8, s8_dense = _with_aliases(place, plain, {}, graph, "s8")
    s8t, s8t_dense = _with_aliases(place, titled, title_vectors, graph, "s8t")
    # S7 (spec 006 FR-7): the hybrid over S1's units, no titles and no aliases. A unit whose
    # text the local aliases left unchanged has the same vector as S8's.
    plain_vectors = {**saved_vectors(folder / "s8", plain).vectors}
    plain_vectors |= saved_vectors(source / "s7", plain).vectors
    s7p = _suite(domain, folder, plain, offsets, "s7", {QWEN: ReusedVectors(plain_vectors)})
    s7p_dense = _dense(s7p, encoder, folder / "s7", costs)
    c1 = _suite(domain, folder, windows, offsets, "c1", {})
    return [
        Built("S1", s1.lexical.rank, s1.units),
        Built("S1t", s7.lexical.rank, s7.units),
        Built("S7", s7p.hybrid(s7p_dense), s7p.units),
        Built("S7t", s7.hybrid(s7_dense), s7.units),
        Built("S8", lambda query: s8.hybrid(s8_dense)(graph.expand(query)), s8.units),
        Built("S8t", lambda query: s8t.hybrid(s8t_dense)(graph.expand(query)), s8t.units),
        Built("C1", c1.lexical.rank, c1.units),
        *([Built("Qwen", s7_dense, s7.units)] if meaning_only else []),
    ]


def _ranked(system: Built, question: DomainQuestion) -> tuple[list[Hit], list[Unit], float]:
    begin = perf_counter()
    hits = system.rank(question.text)
    elapsed = (perf_counter() - begin) * 1000
    units = [system.units[hit.index] for hit in hits]
    kept = [unit for unit in units if unit.source_id != question.own_document]
    return hits, kept, elapsed


def _question_scores(
    domain: Domain, question: DomainQuestion, units: Sequence[Unit], budget: int
) -> dict[str, float]:
    """Span or document recall and crowding; a product-brief question is scored by the spec 004
    package scorer instead, which adds current recall, all values and contamination."""
    found = scored(question, units, budget)
    package = domain.package_questions.get(question.id)
    if package is None:
        return found
    returned = [Returned(u.source_id, u.evidence, 0.0, float(u.tokens)) for u in units]
    metrics = dict(score_question(package, returned, budget).metrics)
    found["recall"] = metrics.pop("evidence_recall")
    return found | metrics


def run_domain(
    domain: Domain,
    encoder: ScaleEncoder,
    offsets: Offsets,
    folder: Path,
    vectors_from: Path | None = None,
) -> dict[str, object]:
    """Every system on every question at both budgets, with latency and the alias counts."""
    folder.mkdir(parents=True, exist_ok=True)
    graph = alias_graph(domain.documents)
    costs: dict[str, float] = {}
    systems = build_systems(domain, encoder, offsets, folder, graph, vectors_from, costs)
    sources = {doc.id: doc for doc in domain.documents}
    # Each of the largest sources stands for a persona allowed to see only it (RFC-0002).
    groups = persona_groups(sources)
    cells: list[dict[str, object]] = []
    for system in systems:
        LOG.info("%s: running %s on %d questions", domain.name, system.name, len(domain.questions))
        per_budget: dict[int, dict[str, dict[str, float]]] = {budget: {} for budget in BUDGETS}
        times: dict[str, float] = {}
        checked = invalid = 0
        access: Counter[str] = Counter()
        audited: set[int] = set()
        with (folder / f"{system.name.lower()}.jsonl").open("w") as returned:
            for question in domain.questions:
                hits, units, elapsed = _ranked(system, question)
                times[question.id] = elapsed
                for budget in BUDGETS:
                    per_budget[budget][question.id] = _question_scores(
                        domain, question, units, budget
                    )
                if domain.permissions:
                    audit_hits(hits, system.units, sources, groups, audited, access)
                for unit in within_budget(units, max(BUDGETS)):
                    checked += 1
                    invalid += not unit.resolves(sources[unit.source_id])
                kept = [[u.source_id, u.start, u.end, u.tokens] for u in units[:256]]
                returned.write(json.dumps({"qid": question.id, "units": kept}) + "\n")
        for budget, scores in per_budget.items():
            cells.append(
                {
                    "system": system.name,
                    "budget": budget,
                    "per_question": scores,
                    "p50_ms": float(np.percentile(list(times.values()), 50)),
                    "p95_ms": float(np.percentile(list(times.values()), 95)),
                    "ms_per_question": times,
                    "units": len(system.units),
                    "citations_checked": checked,
                    "citations_invalid": invalid,
                    "access": dict(access) if domain.permissions else None,
                }
            )
    return {
        "domain": domain.name,
        "documents": len(domain.documents),
        "questions": len(domain.questions),
        "excluded": dict(Counter(domain.excluded.values())),
        "parse_failures": dict(domain.parse_failures),
        "documents_excluded": dict(Counter(domain.documents_excluded.values())),
        "subsample": (
            domain.subsample | {"documents": len(domain.documents)} if domain.subsample else None
        ),
        "aliases": dict(Counter(item.kind for item in graph.aliases)),
        "ambiguous_aliases": len(graph.ambiguous),
        "lineage_links": len(graph.lineage),
        "index_costs": costs,
        # Query length in Qwen tokens, without the instruction prefix, for latency by length.
        "query_tokens": {q.id: encoder.tokens(q.text) for q in domain.questions},
        # Queries over the encoder's cap even before the instruction prefix it adds.
        "queries_cut": encoder.cut([q.text for q in domain.questions]),
        "cells": cells,
    }


def pool_domain(
    domain: Domain,
    encoder: ScaleEncoder,
    offsets: Offsets,
    folder: Path,
    vectors_from: Path | None = None,
) -> tuple[list[dict[str, object]], dict[str, float]]:
    """Each blind question's pool, built unseen: the six systems' 8K units, BM25's (S1's) top
    20 and Qwen's top 20, deduplicated and shuffled. Rankings are never written."""
    folder.mkdir(parents=True, exist_ok=True)
    costs: dict[str, float] = {}
    graph = alias_graph(domain.documents)
    built = build_systems(
        domain, encoder, offsets, folder, graph, vectors_from, costs, meaning_only=True
    )
    systems = {system.name: system for system in built}
    sources = {doc.id: doc for doc in domain.documents}
    pools: list[dict[str, object]] = []
    for question in domain.questions:
        ranked = {name: _ranked(system, question)[1] for name, system in systems.items()}
        six = [
            within_budget(units, PRIMARY_BUDGET) for name, units in ranked.items() if name != "Qwen"
        ]
        found = pool(question, six, ranked["S1"], ranked["Qwen"], sources)
        pools.append(
            {"id": question.id, "text": question.text, "candidates": [asdict(c) for c in found]}
        )
    return pools, costs
