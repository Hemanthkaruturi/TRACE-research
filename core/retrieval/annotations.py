import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from typing import cast

from core.retrieval.corpus import Document, Question, stable_order

_ISO_DATE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
_WRITTEN_DATE = re.compile(
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{1,2},\s+\d{4}\b",
    re.IGNORECASE,
)
_SUFFIXES = {"inc", "llc", "ltd", "corp", "corporation", "limited", "plc", "co"}


def parse_dates(text: str) -> set[str]:
    values = set()
    for pattern, style in ((_ISO_DATE, None), (_WRITTEN_DATE, "%B %d, %Y")):
        for match in pattern.finditer(text):
            value = match.group()
            try:
                parsed = (
                    date.fromisoformat(value)
                    if style is None
                    else datetime.strptime(value, style).date()
                )
            except ValueError:
                continue
            values.add(parsed.isoformat())
    return values


def date_scores(rows: Sequence[tuple[str, str, tuple[str, ...]]]) -> dict[str, int]:
    expected, anywhere, corrected, legacy = 0, 0, 0, 0
    for body, annotated, _ in rows:
        if not annotated:
            continue
        expected += 1
        anywhere += annotated in body
        corrected += annotated in parse_dates(body)
        legacy += annotated in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", body)
    return {
        "metadata_labeled": expected,
        "literal_metadata_date_present": anywhere,
        "metadata_matches_original": legacy,
        "metadata_matches_timestamp_aware": corrected,
    }


def alias_key(name: str) -> str:
    parts = re.findall(r"[^\W_]+", name.casefold())
    while parts and parts[-1] in _SUFFIXES:
        parts.pop()
    return " ".join(parts)


def alias_matches(left: str, right: str, acronym: bool = False) -> bool:
    first, second = alias_key(left), alias_key(right)
    if not first or not second:
        return False
    if first == second:
        return True
    if not acronym:
        return False
    for short, long_name in ((first, second), (second, first)):
        words = long_name.split()
        if len(words) > 1 and len(short) >= 2 and short == "".join(word[0] for word in words):
            return True
    return False


def alias_labels() -> list[tuple[str, str, bool]]:
    """Controlled holdout with names, abbreviations, and plausible collisions."""
    return [
        ("Apex Athletics Inc.", "Apex Athletics", True),
        ("North Bay Analytics LLC", "North Bay Analytics", True),
        ("Global Logistics Services", "GLS", True),
        ("River Transport Network", "RTN", True),
        ("Orchid Research Group", "ORG", True),
        ("Thomas R. Hale", "Tom Hale", True),
        ("Elizabeth Park", "Liz Park", True),
        ("Apex Analytics", "Apex Athletics", False),
        ("Marin Ross", "Martin Ross", False),
        ("Global Learning Services", "GLS", False),
        ("Ridge Trail Network", "RTN", False),
        ("North Bay Analytics", "North Bank Analytics", False),
    ]


def alias_scores(rows: Sequence[tuple[str, str, bool]], acronym: bool) -> dict[str, int | float]:
    matches = [alias_matches(left, right, acronym) for left, right, _ in rows]
    true = sum(predicted and gold for predicted, (_, _, gold) in zip(matches, rows, strict=True))
    positives = sum(gold for _, _, gold in rows)
    predicted = sum(matches)
    return {
        "labeled": len(rows),
        "true_positives": true,
        "false_positives": predicted - true,
        "precision": true / max(1, predicted),
        "recall": true / max(1, positives),
    }


def orgforge_questions(
    events: Iterable[dict[str, object]],
    seed: int,
    limit: int,
) -> tuple[list[Question], dict[str, Document]]:
    references: dict[tuple[str, int, str], set[str]] = defaultdict(set)
    docs = {}
    for row in events:
        key, title, body, day = row["doc_id"], row["title"], row["body"], row["day"]
        if not isinstance(key, str) or not isinstance(title, str) or not isinstance(body, str):
            continue
        if not isinstance(day, int) or day < 0 or not title or not body:
            continue
        actors = cast("list[str]", row["actors"])
        for actor in actors:
            if isinstance(actor, str) and actor.strip() and actor.casefold() in body.casefold():
                references[(title, day, actor)].add(key)
                docs[key] = Document(key, title, str(row["doc_type"]), body)
    items = sorted(references, key=lambda item: stable_order(seed, str(item)))[:limit]
    questions = [
        Question(
            f"org-event-{i + 1:04}",
            f'Find the "{title}" records involving {actor} on simulation day {day}.',
            "event-actor-day",
            frozenset(references[item]),
        )
        for i, item in enumerate(items)
        for title, day, actor in [item]
    ]
    selected = {key for q in questions for key in q.gold}
    return questions, {key: value for key, value in docs.items() if key in selected}
