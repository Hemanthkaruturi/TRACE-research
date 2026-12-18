import heapq
import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from hashlib import sha256

type Offsets = Callable[[str], list[tuple[int, int]]]


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    source: str
    text: str
    version: str = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "version", sha256(self.text.encode()).hexdigest())


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    category: str
    gold: frozenset[str]


@dataclass(frozen=True)
class Unit:
    index: int
    source_id: str
    start: int
    end: int
    version: str
    evidence: str
    index_text: str
    tokens: int

    def resolves(self, source: Document) -> bool:
        return (
            self.source_id == source.id
            and self.version == source.version
            and 0 <= self.start < self.end <= len(source.text)
            and source.text[self.start : self.end] == self.evidence
        )


def stable_order(seed: int, value: str) -> bytes:
    return sha256(f"{seed}:{value}".encode()).digest()


def split_questions(
    questions: Sequence[Question], seed: int, limit: int
) -> tuple[list[Question], list[Question]]:
    if not questions:
        raise ValueError("No benchmark questions were available")
    if len({question.id for question in questions}) != len(questions):
        raise ValueError("Benchmark question IDs are not unique")
    groups: dict[str, list[Question]] = defaultdict(list)
    for question in questions:
        groups[question.category].append(question)
    dev, test = [], []
    for category in sorted(groups):
        group = sorted(groups[category], key=lambda item: stable_order(seed, item.id))
        quota = max(1, round(len(group) * min(limit, len(questions)) / len(questions)))
        sample = group[:quota]
        dev_count = max(1, round(len(sample) * 0.2)) if len(sample) > 1 else 0
        dev.extend(sample[:dev_count])
        test.extend(sample[dev_count:])
    return dev, test


def select_pool(
    documents: Iterable[Document], required: frozenset[str], seed: int, capacity: int
) -> tuple[list[Document], frozenset[str]]:
    retained: dict[str, Document] = {}

    def distractors() -> Iterable[Document]:
        for document in documents:
            if document.id in required:
                retained[document.id] = document
            else:
                yield document

    extra = heapq.nsmallest(capacity, distractors(), key=lambda item: stable_order(seed, item.id))
    ready = list(retained.values()) + extra
    return list({doc.id: doc for doc in ready}.values()), required.difference(retained)


def make_tiers(
    documents: Sequence[Document],
    required: frozenset[str],
    sizes: Sequence[int],
    count: Callable[[str], int],
) -> dict[int, tuple[list[Document], int]]:
    gold = [doc for doc in documents if doc.id in required]
    others = iter(doc for doc in documents if doc.id not in required)
    selected = list(gold)
    total = sum(count(doc.text) for doc in selected)
    tiers = {}
    for size in sorted(sizes):
        while total < size:
            document = next(others, None)
            if document is None:
                break
            selected.append(document)
            total += count(document.text)
        tiers[size] = (selected.copy(), total)
    return tiers


def _ranges(
    offsets: list[tuple[int, int]], text: str, size: int, structured: bool
) -> Iterable[tuple[int, int]]:
    position = 0
    while position < len(offsets):
        end = min(position + size, len(offsets))
        if structured and end < len(offsets):
            for boundary in range(end - 1, position + size // 2, -1):
                gap = text[offsets[boundary - 1][1] : offsets[boundary][0]]
                if "\n" in gap:
                    end = boundary
                    break
        yield position, end
        position = end


# The text a unit is indexed after, from its document and its start offset.
type Frame = Callable[[Document, int], str]


def indexed(context: str, text: str) -> str:
    """A unit's index text: its context, then its text. Empty context, such as a missing title
    (spec 005 FR-2) or S1's none, adds nothing."""
    return f"{context}\n{text}" if context else text


def unitize(
    documents: Iterable[Document],
    offsets: Offsets,
    size: int = 256,
    structured: bool = False,
    card: str = "none",
    frame: Frame | None = None,
) -> list[Unit]:
    """Units of about size tokens; each is indexed after its frame's prefix when one is given
    (spec 004 document context), else after the title and the card label."""
    units: list[Unit] = []
    for source in documents:
        spans = offsets(source.text)
        if card == "gist":
            spans = spans[:64]
        prefix = source.title
        if card in {"fields", "gist"}:
            prefix = f"{prefix} {source.source}"
        for left, right in _ranges(spans, source.text, size, structured):
            start, end = spans[left][0], spans[right - 1][1]
            evidence = source.text[start:end]
            units.append(
                Unit(
                    len(units),
                    source.id,
                    start,
                    end,
                    source.version,
                    evidence,
                    indexed(prefix if frame is None else frame(source, start), evidence),
                    right - left,
                )
            )
    return units


@dataclass(frozen=True)
class Block:
    """A parsed piece of a file. A table row carries its table's header row and a chat
    message its channel; either becomes a unit of its own, indexed with that header."""

    text: str
    header: str | None = None
    # Headings inside this block: start and end offsets from the block's start, level (1 is
    # the top) and text.
    outline: tuple[tuple[int, int, int, str], ...] = ()


def _windows(
    source: Document, start: int, end: int, offsets: Offsets, size: int, frame: Frame | None
) -> list[Unit]:
    """Units over source.text[start:end], cut into windows of at most size tokens, each indexed
    after its frame's prefix, or the document's title without one."""
    piece = source.text[start:end]
    spans = offsets(piece)
    units = []
    for left, right in _ranges(spans, piece, size, False):
        first, last = start + spans[left][0], start + spans[right - 1][1]
        evidence = source.text[first:last]
        units.append(
            Unit(
                0,
                source.id,
                first,
                last,
                source.version,
                evidence,
                indexed(source.title if frame is None else frame(source, first), evidence),
                right - left,
            )
        )
    return units


def _document_units(
    source: Document, blocks: Sequence[Block], offsets: Offsets, size: int, frame: Frame | None
) -> list[Unit]:
    made: list[Unit] = []
    span: tuple[int, int] | None = None
    packed = 0
    position = 0
    for block in blocks:
        start, end = position, position + len(block.text)
        position = end + 2
        tokens = len(offsets(block.text))
        if block.header is not None or (span and packed + tokens > size):
            if span:
                made += _windows(source, *span, offsets, size, frame)
            span, packed = None, 0
        if block.header is not None:
            prefix = source.title if frame is None else frame(source, start)
            index_text = indexed(prefix, f"{block.header}\n{block.text}")
            made.append(
                Unit(0, source.id, start, end, source.version, block.text, index_text, tokens)
            )
            continue
        span = (span[0], end) if span else (start, end)
        packed += tokens
    if span:
        made += _windows(source, *span, offsets, size, frame)
    return made


def table_units(
    documents: Iterable[Document],
    blocks: Mapping[str, Sequence[Block]],
    offsets: Offsets,
    size: int = 256,
    frame: Frame | None = None,
) -> list[Unit]:
    """Table-aware units (spec 004 FR-1). A table row or chat message is one unit, indexed
    with its header row or channel; other blocks are packed in order up to size tokens
    without splitting one, and a longer block is windowed. A document's text is its blocks
    joined by blank lines. Index text starts with the frame's prefix when given (spec 004
    FR-3), else the title; evidence and spans are the same either way."""
    units: list[Unit] = []
    for source in documents:
        for unit in _document_units(source, blocks[source.id], offsets, size, frame):
            units.append(replace(unit, index=len(units)))
    return units


def inject_copies(documents: Sequence[Document], seed: int) -> list[Document]:
    selected = sorted(documents, key=lambda doc: stable_order(seed + 1, doc.id))
    result = list(documents)
    for n, source in enumerate(selected[: max(1, round(len(documents) * 0.15))]):
        older = "Archived copy.\n" if n % 2 else ""
        result.append(
            Document(f"copy-{source.id}", source.title, source.source, older + source.text)
        )
    return result


def words(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"\w+", text.casefold()))
