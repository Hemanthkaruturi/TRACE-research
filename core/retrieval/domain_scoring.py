"""Scoring for the cross-domain confirmation (spec 005 FR-5, FR-8): recall of labelled evidence
within a token budget, and two crowding diagnostics. No file or network access."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from core.retrieval.corpus import Unit
from core.retrieval.product_brief import within_budget


@dataclass(frozen=True)
class Gold:
    """Labelled evidence: a whole document, or a character span of it."""

    document: str
    start: int | None = None
    end: int | None = None

    def found_in(self, unit: Unit) -> bool:
        if unit.source_id != self.document:
            return False
        if self.start is None or self.end is None:
            return True
        return unit.start < self.end and self.start < unit.end


@dataclass(frozen=True)
class DomainQuestion:
    id: str
    text: str
    gold: tuple[Gold, ...]
    # The document the question was made from, where a dataset's queries are documents
    # themselves (ArguAna): it is never returned for its own question.
    own_document: str | None = None


def scored(question: DomainQuestion, ranked: Sequence[Unit], budget: int) -> dict[str, float]:
    """Recall of the question's evidence within budget, distinct files, and the largest share
    of the budget's tokens taken by one file."""
    kept = within_budget(ranked, budget)
    found = sum(any(gold.found_in(unit) for unit in kept) for gold in question.gold)
    tokens: Counter[str] = Counter()
    for unit in kept:
        tokens[unit.source_id] += unit.tokens
    total = sum(tokens.values())
    return {
        "recall": found / len(question.gold) if question.gold else 0.0,
        "distinct_files": float(len(tokens)),
        "top_file_share": max(tokens.values()) / total if total else 0.0,
    }
