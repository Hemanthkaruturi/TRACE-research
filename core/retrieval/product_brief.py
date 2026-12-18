"""Scoring for the product-brief track (spec 004 FR-5, FR-6).

Matching, normalisation and metric definitions follow the package's own `eval/score.py`; the
budget counts the tokens the caller measured for each returned unit, and result scores are read.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

import numpy as np

from core.retrieval.scale import interval, paired_difference

Wording = Literal["question", "question_paraphrase"]
WORDINGS: tuple[Wording, ...] = ("question", "question_paraphrase")
METRICS = ("evidence_recall", "current_recall", "conflict_coverage", "all_values", "contamination")
# Contamination is better when lower; the other metrics are better when higher.
LOWER_IS_BETTER = frozenset({"contamination", "false_confidence"})
THRESHOLD_PERCENTILE = 10
CODENAME_TOKENS = re.compile(r"(?<![a-z0-9])(k[0-3]|kestrel|heron)(?![a-z0-9])")
# A codename gap needs a question that names the product, as the method document defines it.
PRODUCT_NAMES = re.compile(r"(?<![a-z0-9])aster \d")
_SEPARATORS = re.compile(r"[|,;\t]")
_SPACES = re.compile(r"\s+")
_GROUPS = {
    "spec": "single facts",
    "date": "single facts",
    "price": "single facts",
    "buried": "buried facts",
    "claims": "claims and messaging",
    "messaging": "claims and messaging",
    "lineup": "lineup and codenames",
    "codename": "lineup and codenames",
    "decision": "lineup and codenames",
    "negative": "cannot be answered",
    "control": "control",
}
_TRAPS = (
    ("copy of", "duplicate"),
    ("prd_aster7", "Aster 7 lineup PRD"),
    ("aster6", "previous generation"),
    ("orion", "tablet"),
    ("slate", "laptop"),
    ("accessories", "accessories"),
    ("competitive", "competitor"),
    ("room_booking", "meeting room"),
    ("faq", "stale retail"),
)


@dataclass(frozen=True)
class Evidence:
    files: frozenset[str]
    anchor: str
    value: str
    status: str
    canon: str | None


@dataclass(frozen=True)
class PackageQuestion:
    id: str
    category: str
    question: str
    question_paraphrase: str
    answerable: bool
    evidence: tuple[Evidence, ...]
    must_not: frozenset[str]

    @property
    def number(self) -> int:
        return int(self.id.lstrip("Q"))

    def wording(self, which: Wording) -> str:
        return self.question if which == "question" else self.question_paraphrase


@dataclass(frozen=True)
class Returned:
    file: str
    text: str
    score: float
    tokens: float


@dataclass(frozen=True)
class QuestionScore:
    metrics: dict[str, float]
    hits: tuple[bool, ...]
    top_score: float | None


def normalise(text: str) -> str:
    text = text.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return _SPACES.sub(" ", _SEPARATORS.sub(" ", text)).strip().lower()


def has_anchor(anchor: str, text: str) -> bool:
    pattern = r"(?<![a-z0-9])" + re.escape(normalise(anchor)) + r"(?![a-z0-9])"
    return re.search(pattern, normalise(text)) is not None


class Sized(Protocol):
    @property
    def tokens(self) -> float: ...


def within_budget[T: Sized](results: Sequence[T], budget: int) -> list[T]:
    """Results in rank order until the budget is spent; the first result always counts."""
    kept: list[T] = []
    used = 0.0
    for result in results:
        used += result.tokens
        if used > budget and kept:
            break
        kept.append(result)
    return kept


def score_question(
    question: PackageQuestion, results: Sequence[Returned], budget: int
) -> QuestionScore:
    top = results[0].score if results else None
    if not question.answerable:
        return QuestionScore({}, (), top)
    got = within_budget(results, budget)
    hits = tuple(
        any(r.file in item.files and has_anchor(item.anchor, r.text) for r in got)
        for item in question.evidence
    )
    metrics = {"evidence_recall": sum(hits) / len(hits)}
    current = [
        hit
        for hit, item in zip(hits, question.evidence, strict=True)
        if item.status.startswith("current")
    ]
    if current:
        metrics["current_recall"] = sum(current) / len(current)
    if question.category.endswith("_conflict"):
        values = {item.canon for item in question.evidence if item.canon}
        seen = {
            item.canon
            for hit, item in zip(hits, question.evidence, strict=True)
            if hit and item.canon
        }
        metrics["conflict_coverage"] = len(seen) / len(values)
        metrics["all_values"] = float(seen == values)
    metrics["contamination"] = float(any(r.file in question.must_not for r in got))
    return QuestionScore(metrics, hits, top)


def folds(
    questions: Sequence[PackageQuestion],
) -> tuple[list[PackageQuestion], list[PackageQuestion]]:
    """Odd- and even-numbered questions; both wordings of a question share its fold."""
    return [q for q in questions if q.number % 2], [q for q in questions if not q.number % 2]


def false_confidence_threshold(top_scores: Sequence[float]) -> float:
    """10th percentile of top-1 scores on the tuning fold's answerable questions."""
    if not top_scores:
        raise ValueError("The tuning fold has no answerable question with a result")
    return float(np.percentile(np.asarray(top_scores, dtype=np.float64), THRESHOLD_PERCENTILE))


def category_group(category: str) -> str:
    return "conflicts" if category.endswith("_conflict") else _GROUPS.get(category, category)


def status_group(status: str) -> str:
    if status.startswith("current") or status in {"latest", "approved", "approved claim"}:
        return "current"
    if status.startswith(("stale", "superseded")) or status in {
        "previous generation",
        "withdrawn",
        "draft",
    }:
        return "stale or superseded"
    if status in {"pending", "rejected", "proposal", "open question", "rumour"}:
        return "pending or rejected"
    return "supporting"


def trap_type(file: str) -> str:
    lowered = file.lower()
    return next((label for key, label in _TRAPS if key in lowered), "other")


def file_type(file: str) -> str:
    return file.rsplit(".", 1)[-1].lower()


def failure_category(
    item: Evidence,
    question: str,
    extracted: Mapping[str, str],
    file_units: Mapping[str, Sequence[str]],
    ranked: Sequence[Returned],
    budget: int,
) -> str:
    """The first failure rule that holds for an evidence item the run missed (plan §1)."""
    if not any(has_anchor(item.anchor, extracted.get(file, "")) for file in item.files):
        return "parsing"
    holding = [
        text
        for file in item.files
        for text in file_units.get(file, ())
        if has_anchor(item.anchor, text)
    ]
    if not holding:
        return "unitization"
    asked = normalise(question)
    if (
        PRODUCT_NAMES.search(asked)
        and not CODENAME_TOKENS.search(asked)
        and any(CODENAME_TOKENS.search(normalise(text)) for text in holding)
    ):
        return "codename gap"
    used = 0.0
    for result in ranked:
        used += result.tokens
        if used > 2 * budget:
            break
        if result.file in item.files and has_anchor(item.anchor, result.text):
            return "budget crowding"
    return "vocabulary gap"


def per_metric(scores: Mapping[str, QuestionScore]) -> dict[str, dict[str, float]]:
    """Question ID to value, for each metric that applies to the question."""
    table: dict[str, dict[str, float]] = defaultdict(dict)
    for qid, score in scores.items():
        for name, value in score.metrics.items():
            table[name][qid] = value
    return dict(table)


def compare(
    values: Mapping[str, float], baseline: Mapping[str, float], metric: str, seed: int
) -> dict[str, object]:
    """Interval, paired difference against S1, and improved/worse question counts."""
    shared = values.keys() & baseline.keys()
    sign = -1 if metric in LOWER_IS_BETTER else 1
    better = sum(sign * (values[key] - baseline[key]) > 0 for key in shared)
    worse = sum(sign * (values[key] - baseline[key]) < 0 for key in shared)
    return {
        "interval": interval(values, seed),
        "versus_bm25": paired_difference(values, baseline, seed),
        "improved": better,
        "worse": worse,
    }


@dataclass(frozen=True)
class Scored:
    """One system, mode and wording at one budget, question by question."""

    scores: dict[str, QuestionScore]
    returned: dict[str, list[Returned]]
    budget: int


def score_run(
    questions: Sequence[PackageQuestion], returned: Mapping[str, list[Returned]], budget: int
) -> Scored:
    scores = {q.id: score_question(q, returned.get(q.id, []), budget) for q in questions}
    return Scored(scores, dict(returned), budget)


def false_confidence(
    questions: Sequence[PackageQuestion], scored: Scored, thresholds: Mapping[str, float]
) -> list[dict[str, object]]:
    """Each question that cannot be answered, its top-1 score and its fold's threshold."""
    rows: list[dict[str, object]] = []
    for q in questions:
        if q.answerable:
            continue
        top = scored.scores[q.id].top_score
        threshold = thresholds[q.id]
        rows.append(
            {
                "id": q.id,
                "top_score": top,
                "threshold": threshold,
                "false_confidence": top is not None and top > threshold,
            }
        )
    return rows


def _mean(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None


def slices(questions: Sequence[PackageQuestion], scored: Scored) -> dict[str, dict[str, object]]:
    """Question metrics by category group; evidence found by status and file type;
    contamination by trap type."""
    by_group: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    by_status: dict[str, list[float]] = defaultdict(list)
    by_type: dict[str, list[float]] = defaultdict(list)
    traps: Counter[str] = Counter()
    answerable = [q for q in questions if q.answerable]
    for q in answerable:
        score = scored.scores[q.id]
        for name, value in score.metrics.items():
            by_group[category_group(q.category)][name].append(value)
        for hit, item in zip(score.hits, q.evidence, strict=True):
            by_status[status_group(item.status)].append(float(hit))
            by_type[file_type(sorted(item.files)[0])].append(float(hit))
        got = within_budget(scored.returned.get(q.id, []), scored.budget)
        traps.update({trap_type(r.file) for r in got if r.file in q.must_not})
    return {
        "question group": {
            group: {name: _mean(values) for name, values in metrics.items()}
            | {"n": len(metrics["evidence_recall"])}
            for group, metrics in sorted(by_group.items())
        },
        "evidence status": {
            k: {"found": _mean(v), "n": len(v)} for k, v in sorted(by_status.items())
        },
        "file type": {k: {"found": _mean(v), "n": len(v)} for k, v in sorted(by_type.items())},
        "trap type": {
            k: {"questions": n, "share": n / len(answerable)} for k, n in sorted(traps.items())
        },
    }


def failures(
    questions: Sequence[PackageQuestion],
    scored: Scored,
    extracted: Mapping[str, str],
    file_units: Mapping[str, Sequence[str]],
    wording: Wording,
) -> dict[str, dict[str, object]]:
    """Counts per failure category, with up to two examples each (method document)."""
    counts: Counter[str] = Counter()
    examples: dict[str, list[str]] = defaultdict(list)
    for q in questions:
        if not q.answerable:
            continue
        ranked = scored.returned.get(q.id, [])
        for hit, item in zip(scored.scores[q.id].hits, q.evidence, strict=True):
            if hit:
                continue
            reason = failure_category(
                item, q.wording(wording), extracted, file_units, ranked, scored.budget
            )
            counts[reason] += 1
            if len(examples[reason]) < 2:
                examples[reason].append(f"{q.id}: {sorted(item.files)[0]} :: {item.anchor}")
        got = within_budget(ranked, scored.budget)
        for trap in sorted({trap_type(r.file) for r in got if r.file in q.must_not}):
            reason = f"contamination: {trap}"
            counts[reason] += 1
            if len(examples[reason]) < 2:
                examples[reason].append(q.id)
    return {k: {"count": counts[k], "examples": examples[k]} for k in sorted(counts)}
