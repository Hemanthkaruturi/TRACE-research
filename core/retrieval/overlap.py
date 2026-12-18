import re
from collections.abc import Iterable, Mapping, Sequence

from core.retrieval.corpus import Document, Question

_WORD = re.compile(r"[a-z0-9](?:[a-z0-9_.\-]*[a-z0-9])?")
_STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "of",
        "to",
        "in",
        "on",
        "for",
        "and",
        "or",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "by",
        "with",
        "what",
        "which",
        "who",
        "whom",
        "how",
        "when",
        "where",
        "why",
        "that",
        "this",
        "these",
        "those",
        "it",
        "its",
        "as",
        "at",
        "from",
        "did",
        "does",
        "do",
        "has",
        "have",
        "had",
        "our",
        "we",
        "you",
        "your",
        "their",
        "there",
        "any",
        "all",
        "about",
        "into",
        "than",
        "then",
        "if",
        "not",
        "no",
        "can",
        "could",
        "would",
        "should",
        "will",
        "per",
        "vs",
    ]
)
THIRDS = ("low", "mid", "high")


def content_words(text: str) -> frozenset[str]:
    return frozenset(
        word for word in _WORD.findall(text.lower()) if len(word) > 2 and word not in _STOP
    )


def shared_words(question: str, documents: Iterable[str]) -> frozenset[str]:
    present: set[str] = set()
    for document in documents:
        present |= content_words(document)
    return content_words(question) & present


def shared_fraction(question: str, shared: frozenset[str]) -> float:
    words = content_words(question)
    return len(words & shared) / len(words) if words else 0.0


def tercile_cuts(fractions: Sequence[float]) -> tuple[float, float]:
    """Cut points that place a third of the given fractions below each."""
    if len(fractions) < 3:
        raise ValueError("At least three questions are needed to form overlap thirds")
    ordered = sorted(fractions)
    return ordered[len(ordered) // 3], ordered[2 * len(ordered) // 3]


def third(fraction: float, cuts: tuple[float, float]) -> str:
    if fraction < cuts[0]:
        return "low"
    return "mid" if fraction < cuts[1] else "high"


def overlap_thirds(
    original: Sequence[Question], paraphrased: Sequence[Question], docs: Mapping[str, Document]
) -> tuple[tuple[float, float], dict[str, dict[str, str]]]:
    """Cut points come from the original labelled questions and are reused for the rewrites."""
    shared = {
        q.id: shared_words(q.text, [docs[key].title + "\n" + docs[key].text for key in q.gold])
        for q in original
        if q.gold
    }
    before = {q.id: shared_fraction(q.text, shared[q.id]) for q in original if q.id in shared}
    cuts = tercile_cuts(list(before.values()))
    after = {q.id: shared_fraction(q.text, shared[q.id]) for q in paraphrased if q.id in shared}
    return cuts, {
        "original": {key: third(value, cuts) for key, value in before.items()},
        "paraphrased": {key: third(value, cuts) for key, value in after.items()},
    }


_RAW = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9_.\-]*[A-Za-z0-9])?")


def protected_terms(text: str) -> frozenset[str]:
    """Names, versions, dates and numbers a rewrite must keep: tokens with a digit, hyphen or
    underscore, and capitalised tokens other than the first word."""
    terms = set()
    for position, token in enumerate(_RAW.findall(text)):
        marked = any(char.isdigit() or char in "-_" for char in token)
        if marked or (position > 0 and len(token) > 1 and token[0].isupper()):
            terms.add(token)
    return frozenset(terms)


REUSE_LIMIT = 0.25


def reuse(original: str, rewrite: str) -> float:
    """Share of the rewrite's content words, protected terms aside, found in the original."""
    words = content_words(rewrite) - {term.lower() for term in protected_terms(original)}
    return len(words & content_words(original)) / len(words) if words else 0.0
