"""Statistics and the decision rule of the cross-domain confirmation (spec 005 FR-9, FR-10;
RFC-0006 §4). Values are percentage points; nothing here reads files or the network."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from config.confirmation import (
    ALPHA,
    INDEX_USD_PER_MILLION_LIMIT,
    LENGTH_BANDS,
    P95_LIMIT_MS,
    SHORT_QUERY_TOKENS,
    WARNING_POINTS,
)


@dataclass(frozen=True)
class Comparison:
    domain: str
    wording: str
    system: str
    against: str
    value: float
    low: float
    high: float
    # One-sided bootstrap p-value for a gain: the share of replicates at or below zero.
    p: float
    improved: int
    worsened: int

    @property
    def clear_loss(self) -> bool:
        return self.high < 0

    @property
    def warning(self) -> bool:
        return self.value < WARNING_POINTS and not self.clear_loss


def _bounds(replicates: np.ndarray) -> tuple[float, float, float]:
    ordered = np.sort(replicates)
    count = len(ordered)
    return (
        float(ordered[int(0.025 * (count - 1))]),
        float(ordered[int(0.975 * (count - 1))]),
        float(np.mean(ordered <= 0)),
    )


def compare(
    key: tuple[str, str, str, str],
    system: Mapping[str, float],
    against: Mapping[str, float],
    seed: int,
    resamples: int,
) -> Comparison:
    """system minus against, in points, over the questions both measured, paired by question."""
    shared = sorted(system.keys() & against.keys())
    if not shared:
        raise ValueError(f"No shared questions for {key}")
    gaps = 100 * np.array([system[q] - against[q] for q in shared], dtype=np.float64)
    picks = np.random.default_rng(seed).integers(0, len(gaps), size=(resamples, len(gaps)))
    low, high, p = _bounds(gaps[picks].mean(axis=1))
    return Comparison(
        *key, float(gaps.mean()), low, high, p, int((gaps > 0).sum()), int((gaps < 0).sum())
    )


def domain_average(
    gaps: Mapping[str, Mapping[str, float]], seed: int, resamples: int
) -> tuple[float, float, float]:
    """Mean over domains, each weighted equally, of each domain's mean gap in points; questions
    are resampled within their domain. Returns the value and its 95% interval."""
    rng = np.random.default_rng(seed)
    domains = [100 * np.array(list(per.values()), dtype=np.float64) for per in gaps.values()]
    replicates = np.mean(
        [
            values[rng.integers(0, len(values), size=(resamples, len(values)))].mean(axis=1)
            for values in domains
        ],
        axis=0,
    )
    low, high, _ = _bounds(replicates)
    return float(np.mean([values.mean() for values in domains])), low, high


def holm(comparisons: Sequence[Comparison], alpha: float = ALPHA) -> list[Comparison]:
    """The gains that survive Holm's step-down adjustment."""
    ordered = sorted(comparisons, key=lambda item: item.p)
    kept: list[Comparison] = []
    for rank, item in enumerate(ordered):
        if item.p > alpha / (len(ordered) - rank):
            break
        kept.append(item)
    return kept


@dataclass(frozen=True)
class Decision:
    outcome: str
    reasons: tuple[str, ...]
    title_context: str
    warnings: tuple[Comparison, ...]
    wins: tuple[Comparison, ...]


@dataclass(frozen=True)
class Band:
    label: str
    questions: int
    p50_ms: float
    p95_ms: float


@dataclass(frozen=True)
class Latency:
    """Query latency split by query length; None where no question falls in the range."""

    short_p95_ms: float | None
    long_p95_ms: float | None
    bands: tuple[Band, ...]


def _p95(values: Sequence[float]) -> float | None:
    return float(np.percentile(values, 95)) if values else None


def latency(ms: Mapping[str, float], tokens: Mapping[str, int]) -> Latency:
    """ms and tokens are per question: milliseconds to answer and the query's Qwen tokens."""
    bands = []
    for low, high in LENGTH_BANDS:
        times = [ms[q] for q in ms if tokens[q] >= low and (high is None or tokens[q] <= high)]
        if times:
            label = f"{low}–{high}" if high is not None else f"over {low - 1}"
            p50 = float(np.percentile(times, 50))
            bands.append(Band(label, len(times), p50, float(np.percentile(times, 95))))
    short = [ms[q] for q in ms if tokens[q] <= SHORT_QUERY_TOKENS]
    long = [ms[q] for q in ms if tokens[q] > SHORT_QUERY_TOKENS]
    return Latency(_p95(short), _p95(long), tuple(bands))


def _losses(rows: Sequence[Comparison], system: str, against: str) -> list[Comparison]:
    return [r for r in rows if r.system == system and r.against == against and r.clear_loss]


def decide(
    rows: Sequence[Comparison],
    average: Mapping[str, tuple[float, float, float]],
    p95_ms: Mapping[str, float],
    index_usd_per_million: float,
    alias_failed: Sequence[str] = (),
) -> Decision:
    """RFC-0006 §4, with rule 3 as amended by spec 006. rows hold every domain and wording;
    average holds the cross-domain averages against S1 on the original questions of each
    candidate measured (S8t, S7t, S8, S7); p95_ms is over queries up
    to SHORT_QUERY_TOKENS tokens on the reference host. alias_failed names the domains whose
    alias graph failed G1 after the one fix round allowed: the graph then fails rule 2."""
    reasons: list[str] = []
    # Rule 3, amended 2026-12-19: titles stay only if neither BM25 nor S8 loses clearly by them.
    title_lost = _losses(rows, "S1t", "S1") + _losses(rows, "S8t", "S8")
    title = "dropped" if title_lost else "kept"
    if title_lost:
        where = sorted(
            {f"{r.system} against {r.against} in {r.domain} ({r.wording})" for r in title_lost}
        )
        reasons.append("title context loses clearly: " + "; ".join(where))
    # Rule 3 as amended by spec 006 (RFC-0007 §4): with titles dropped, the candidate is the
    # title-free version of rule 2's choice, and rule 1 is applied to that system.
    full, fallback = ("S8", "S7") if title_lost else ("S8t", "S7t")
    lost = _losses(rows, full, "S1")
    warnings = tuple(r for r in rows if r.warning)
    wins = tuple(holm([r for r in rows if r.system == full and r.against == "S1"]))
    if lost:
        domains = sorted({f"{r.domain} ({r.wording})" for r in lost})
        reasons.append(f"{full} loses clearly to BM25 in " + ", ".join(domains))
        outcome = "generic fix and rerun needed: " + ", ".join(sorted({r.domain for r in lost}))
        return Decision(outcome, tuple(reasons), title, warnings, wins)

    def passes(system: str) -> bool:
        if system not in average or system not in p95_ms:
            reasons.append(f"{system} was not measured in these runs")
            return False
        value, low, _ = average[system]
        cheap = index_usd_per_million <= INDEX_USD_PER_MILLION_LIMIT
        fast = p95_ms[system] <= P95_LIMIT_MS
        if low <= 0:
            reasons.append(f"{system}'s average gain {value:+.1f} has an interval reaching zero")
        if not fast:
            reasons.append(f"{system}'s p95 {p95_ms[system]:.0f} ms is over {P95_LIMIT_MS:.0f}")
        if not cheap:
            reasons.append(
                f"indexing at ${index_usd_per_million:.3f} per 1M tokens is over the limit"
            )
        return low > 0 and fast and cheap

    alias_lost = _losses(rows, "S8t", "S7t")
    alias_helps = holm([r for r in rows if r.system == "S8t" and r.against == "S7t"])
    if alias_lost:
        reasons.append(
            "the alias graph loses clearly in " + ", ".join(r.domain for r in alias_lost)
        )
    elif not alias_helps:
        reasons.append("the alias graph helps in no domain")
    if alias_failed:
        reasons.append("the alias graph failed G1 in " + ", ".join(sorted(alias_failed)))
    if passes(full) and not alias_lost and alias_helps and not alias_failed:
        return Decision(f"{full} is the default", tuple(reasons), title, warnings, wins)
    if not _losses(rows, fallback, "S1") and passes(fallback):
        outcome = f"{fallback} is the default, with the alias graph as an option"
        return Decision(outcome, tuple(reasons), title, warnings, wins)
    return Decision("no default change: BM25 stays", tuple(reasons), title, warnings, wins)
