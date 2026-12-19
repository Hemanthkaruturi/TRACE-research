"""G1's alias precision (RFC-0006 §7): settled ratings by domain and alias kind. A domain passes
at 45 of 50 correct, the same share of a shorter sheet (Hemanth, 2026-12-19)."""

from collections.abc import Sequence
from dataclasses import dataclass

from config.confirmation import ALIAS_PASS_CORRECT, ALIAS_SAMPLE


@dataclass(frozen=True)
class Precision:
    correct: int
    rated: int

    @property
    def passes(self) -> bool:
        return self.rated > 0 and self.correct * ALIAS_SAMPLE >= ALIAS_PASS_CORRECT * self.rated

    def __str__(self) -> str:
        return f"{self.correct} of {self.rated} ({100 * self.correct / self.rated:.0f}%)"


@dataclass(frozen=True)
class DomainPrecision:
    overall: Precision
    by_kind: dict[str, Precision]


def alias_precision(ratings: Sequence[tuple[str, bool]]) -> DomainPrecision:
    """ratings are (alias kind, settled correct) for one domain's sheet."""
    kinds = {
        kind: Precision(
            sum(ok for k, ok in ratings if k == kind), sum(k == kind for k, _ in ratings)
        )
        for kind in sorted({kind for kind, _ in ratings})
    }
    return DomainPrecision(Precision(sum(ok for _, ok in ratings), len(ratings)), kinds)
