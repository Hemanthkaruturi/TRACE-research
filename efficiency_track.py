"""Spec 006 run phases: the equivalence checks (FR-3), each writing its part of one record per
domain under runs/efficiency/equivalence. The comparisons themselves are in
connectors/results/equivalence.py; this module reads their inputs."""

import json
import logging
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from config.confirmation import SEED, VECTOR_SAMPLE
from confirmation_track import _base_domain, encoder_and_offsets
from connectors.results.equivalence import (
    Equivalence,
    context_agreement,
    equivalent_expansions,
    vector_agreement,
)
from connectors.results.freeze import QUESTIONS, slug
from connectors.search.domain_runner import saved_vectors, unit_key
from connectors.search.scale_models import ScaleEncoder
from core.retrieval.aliases import alias_graph
from core.retrieval.context import title_frame
from core.retrieval.corpus import Offsets, table_units
from entrypoints.cli.pilot import ConfirmationOptions

LOG = logging.getLogger(__name__)
EQUIVALENCE = Path("runs/efficiency/equivalence")


def _record(name: str, **fields: object) -> dict[str, object]:
    """Merge fields into the domain's record and restate its verdict."""
    EQUIVALENCE.mkdir(parents=True, exist_ok=True)
    path = EQUIVALENCE / f"{slug(name)}.json"
    record: dict[str, object] = json.loads(path.read_text()) if path.exists() else {"domain": name}
    record |= fields
    expansions = record.get("expansions")
    cosine = record.get("min_cosine")
    contexts = record.get("contexts") or {}
    checks = Equivalence(
        (int(expansions[0]), int(expansions[1])) if isinstance(expansions, list) else None,
        float(cosine) if isinstance(cosine, int | float) else None,
        {
            str(k): (int(v[0]), int(v[1]))
            for k, v in (contexts.items() if isinstance(contexts, dict) else [])
        },
    )
    record["failed"] = checks.failed
    record["rescore"] = bool(checks.failed)
    path.write_text(json.dumps(record, indent=1) + "\n")
    LOG.info("%s: %s", name, checks.failed or "equivalent so far")
    return record


def check_expansions(name: str) -> int:
    """Check 1: every frozen question of the domain, in every wording, expands the same."""
    domain, _ = _base_domain(name, "original")
    graph = alias_graph(domain.documents)
    texts = [
        json.loads(line)["text"]
        for path in sorted(Path(QUESTIONS).glob(f"{slug(name)}--*.jsonl"))
        for line in path.read_text().splitlines()
    ]
    _record(name, expansions=list(equivalent_expansions(graph, texts)))
    return 0


def check_vectors(name: str, encoder: ScaleEncoder, offsets: Offsets, t013: Path) -> int:
    """Check 2: a seeded sample of the domain's titled units, embedded with the new batching,
    against the T013 vectors saved for the same unit text."""
    domain, _ = _base_domain(name, "original")
    titled = table_units(domain.documents, domain.blocks, offsets, frame=title_frame)
    saved = saved_vectors(t013 / "s7t", titled).vectors
    known = [unit for unit in titled if unit_key(unit) in saved]
    rng = np.random.default_rng(SEED)
    picked = sorted(rng.choice(len(known), min(VECTOR_SAMPLE, len(known)), replace=False))
    sample = [known[row] for row in picked]
    new = encoder.embed([unit.index_text for unit in sample])
    old = np.vstack([saved[unit_key(unit)] for unit in sample])
    _record(name, min_cosine=vector_agreement(old, new), vector_sample=len(sample))
    return 0


def check_contexts(name: str, runs: Sequence[Path]) -> int:
    """Check 3: pairs of (RFC-0006 run, new run) folders, one pair per wording."""
    if len(runs) % 2:
        raise ValueError("equivalence-contexts needs --runs as old/new pairs")
    contexts: dict[str, tuple[int, int]] = {}
    for old, new in zip(runs[::2], runs[1::2], strict=True):
        wording = json.loads((new / "results.json").read_text())["wording"]
        for ranked in sorted((old / "domain").glob("*.jsonl")):
            pair = [
                {
                    item["qid"]: item["units"]
                    for item in map(
                        json.loads, (folder / "domain" / ranked.name).read_text().splitlines()
                    )
                }
                for folder in (old, new)
            ]
            contexts[f"{wording}:{ranked.stem}"] = context_agreement(*pair)
    _record(name, contexts={key: list(value) for key, value in contexts.items()})
    return 0


def run_efficiency(options: ConfirmationOptions) -> int:
    """The spec 006 phases; check_freeze() is the caller's job for the vector check's host."""
    if options.domain is None:
        raise ValueError(f"{options.phase} needs --domain")
    if options.phase == "equivalence-expansions":
        return check_expansions(options.domain)
    if options.phase == "equivalence-contexts":
        return check_contexts(options.domain, options.runs)
    if options.vectors_from is None:
        raise ValueError("equivalence-vectors needs --vectors-from (a T013 domain folder)")
    encoder, offsets = encoder_and_offsets(options.device)
    return check_vectors(options.domain, encoder, offsets, options.vectors_from)
