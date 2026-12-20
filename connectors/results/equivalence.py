"""Spec 006 FR-3: the checks that let the RFC-0006 accuracy results carry over. Each is a pure
comparison over inputs the run phase reads; nothing here opens a file or runs a system."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from config.confirmation import CONTEXT_AGREEMENT, PRIMARY_BUDGET, VECTOR_COSINE
from core.retrieval.aliases import AliasGraph
from core.retrieval.product_brief import within_budget


def expanded_as_rfc_0006(graph: AliasGraph, query: str) -> str:
    """The expansion exactly as the RFC-0006 runs computed it, name list and patterns built
    per query. Kept as the fixed reference that check 1 compares the built-once list with."""
    names = {
        item.alias: (item.alias, item.name)
        for item in graph.aliases
        if item.scope == "global" and item.alias.lower() not in graph.ambiguous
    }
    lowered = query.lower()
    added: list[str] = []
    named = query
    for code, product in sorted(names.values(), key=lambda item: -len(item[1])):
        pattern = rf"(?<![\w]){re.escape(product)}(?![\w])"
        if re.search(pattern, named, re.IGNORECASE):
            added.append(code)
            named = re.sub(pattern, " ", named, flags=re.IGNORECASE)
    for code, product in names.values():
        if re.search(rf"(?<![\w]){re.escape(code.lower())}(?![\w])", lowered):
            added.append(product)
    fresh = [term for term in dict.fromkeys(added) if term.lower() not in lowered]
    return " ".join([query, *fresh])


def equivalent_expansions(graph: AliasGraph, queries: Sequence[str]) -> tuple[int, int]:
    """Check 1: how many queries expand the same with the built-once list, out of all."""
    same = sum(graph.expand(query) == expanded_as_rfc_0006(graph, query) for query in queries)
    return same, len(queries)


def vector_agreement(old: NDArray[np.float32], new: NDArray[np.float32]) -> float:
    """Check 2: the lowest cosine between paired rows."""
    if old.shape != new.shape:
        raise ValueError(f"vector shapes differ: {old.shape} and {new.shape}")
    unit_old = old / np.maximum(np.linalg.norm(old, axis=1, keepdims=True), 1e-12)
    unit_new = new / np.maximum(np.linalg.norm(new, axis=1, keepdims=True), 1e-12)
    return float(np.min(np.sum(unit_old * unit_new, axis=1)))


@dataclass(frozen=True)
class SavedUnit:
    """One returned unit as a run saved it: document, span and tokens."""

    source: str
    start: int
    end: int
    tokens: int

    def __len__(self) -> int:
        return self.tokens


type Saved = Mapping[str, Sequence[Sequence[str | int]]]


def _context(units: Sequence[Sequence[str | int]]) -> frozenset[SavedUnit]:
    saved = [SavedUnit(str(u[0]), int(u[1]), int(u[2]), int(u[3])) for u in units]
    return frozenset(within_budget(saved, PRIMARY_BUDGET))


def context_agreement(old: Saved, new: Saved) -> tuple[int, int]:
    """Check 3 for one system: questions whose 8K context set is identical, out of all the
    old run's questions (a question missing from the new run counts as different)."""
    same = sum(qid in new and _context(old[qid]) == _context(new[qid]) for qid in old)
    return same, len(old)


@dataclass(frozen=True)
class Equivalence:
    """One domain's checks; None where a check has not run."""

    expansions: tuple[int, int] | None = None
    min_cosine: float | None = None
    contexts: Mapping[str, tuple[int, int]] | None = None

    @property
    def failed(self) -> list[str]:
        failures = []
        if self.expansions is not None and self.expansions[0] != self.expansions[1]:
            failures.append("expansions differ")
        if self.min_cosine is not None and self.min_cosine < VECTOR_COSINE:
            failures.append(f"a vector at cosine {self.min_cosine:.5f}")
        for system, (same, total) in (self.contexts or {}).items():
            if total and same / total < CONTEXT_AGREEMENT:
                failures.append(f"{system} context sets identical on {same} of {total}")
        return failures
