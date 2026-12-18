"""The alias graph (spec 005 FR-3, RFC-0006 §4): different names for the same thing, read only
from what the documents say, with the same rules in every domain.

Global aliases (short forms, codenames, also-known-as names, tickers) expand the query. Local
aliases (contract definitions, surnames) mean different things in different files, so they only
add the full name to the index text of units in the document that defines them.
"""

import re
from collections import defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from core.retrieval.codenames import Codename, CodenameBook, codenames
from core.retrieval.corpus import Document

# A capitalised word; a dot only inside it ("U.S"), so a name never runs past a sentence end.
_WORD = r"[A-Z](?:[\w&'-]|\.(?=[A-Z]))*"
_LINK = r"(?:of|and|for|de|&)"
_SUFFIX = r"(?:,? (?:Inc|LLC|Ltd|Corp|Corporation|Co|plc|L\.P|N\.A|S\.A|AG|GmbH)\.?)?"
_NAME = rf"{_WORD}(?:(?: {_LINK})* (?:{_WORD}|\d+)){{0,6}}{_SUFFIX}"
_BRACKET = re.compile(
    rf"(?P<name>{_NAME}) \((?P<the>the |hereinafter (?:referred to as )?(?:the )?)?"
    r"(?P<quote>[\"“'])?(?P<short>[^()\"”'\n]{1,40}?)[\"”']?\)"
)
_KNOWN_AS = re.compile(
    rf"(?P<name>{_NAME}),? \(?(?:formerly(?: known as)?|also (?:known as|called)|"
    rf"[dfa]/[bka]/a|doing business as) (?P<other>{_NAME})"
)
_LINEAGE = re.compile(
    rf"(?P<name>{_NAME}) \((?:the )?(?:predecessor|successor|previous generation|"
    rf"next generation)\b[^)]*?(?P<other>{_NAME})\)"
)
_TICKER = re.compile(
    rf"(?P<name>{_NAME}) \((?:NASDAQ|Nasdaq|NYSE(?: American)?|AMEX|LSE|TSX|OTC)\s*:\s*"
    r"(?P<ticker>[A-Z][A-Z.]{0,5})\)"
)
_PERSON = r"[A-Z][a-z]+(?: [A-Z]\.)?(?: [A-Z][a-z]+){1,2}"
_PEOPLE = re.compile(
    rf"\b(?:(?:Mr|Ms|Mrs|Dr|Prof)\.? |(?:Chair(?:man|woman)?|President|Governor|Senator|Judge|"
    rf"CEO|Secretary|Minister) )(?P<full>{_PERSON})|(?P<said>{_PERSON}) (?:said|says|told)\b"
)


@dataclass(frozen=True)
class Alias:
    alias: str
    name: str
    kind: str
    scope: str  # global or local
    document: str
    start: int
    end: int


@dataclass(frozen=True)
class AliasGraph:
    aliases: tuple[Alias, ...]
    # Global aliases that name more than one thing, and lineage links: never expanded.
    ambiguous: tuple[str, ...]
    lineage: tuple[Alias, ...]

    def expand(self, query: str) -> str:
        """The query with the other names of everything it names, as S6 expands codenames."""
        names = {
            item.alias: Codename(item.alias, item.name, (item.document,))
            for item in self.aliases
            if item.scope == "global" and item.alias.lower() not in self.ambiguous
        }
        return CodenameBook(names, ()).expand(query)

    def local_names(self, document: str, text: str) -> list[str]:
        """Full names of the local aliases a unit of document uses without naming them."""
        found = [
            item.name
            for item in self.aliases
            if item.scope == "local" and item.document == document
            if re.search(rf"(?<!\w){re.escape(item.alias)}(?!\w)", text) and item.name not in text
        ]
        return list(dict.fromkeys(found))


def _initials_fit(short: str, name: str) -> bool:
    initials = "".join(word[0] for word in name.split() if word[0].isupper())
    letters = iter(initials)
    return short[0] == initials[0] and all(letter in letters for letter in short)


def _short_form(short: str, name: str) -> bool:
    """An acronym of the name's capitalised words, or words each found in the name, whole or
    as the start of a longer word ("Fed" for "Federal")."""
    if re.fullmatch(r"[A-Z][A-Z&]{1,7}", short):
        return _initials_fit(short, name)
    words = re.findall(r"[\w&'-]+", name)
    return all(
        any(word == part or (len(part) >= 3 and word.startswith(part)) for word in words)
        for part in short.split()
    )


def _bare(name: str) -> str:
    """A name without the sentence-initial article the pattern may have taken in."""
    return name.removeprefix("The ")


def _fitted(short: str, name: str) -> str:
    """The name short stands for. An acronym takes the shortest end of the name its letters
    fit: "International Monetary Fund" for IMF, not "In 2024 International Monetary Fund". A
    short form made of the name's words keeps the whole name, so "Pro" in "Aster 7 Pro Phone"
    and "Aster 6 Pro Phone" stays two meanings."""
    if not re.fullmatch(r"[A-Z][A-Z&]{1,7}", short):
        return name if _short_form(short, name) else ""
    words = name.split()
    for begin in range(len(words) - 1, -1, -1):
        candidate = " ".join(words[begin:])
        if candidate[0].lower() == short[0].lower() and _short_form(short, candidate):
            return candidate
    return ""


def _found(doc: Document) -> Iterator[Alias]:
    text, id_ = doc.text, doc.id
    for match in _BRACKET.finditer(text):
        name, short = _bare(match["name"]), match["short"].strip()
        span = (match.start("short"), match.end("short"))
        if re.match(r"(?:working )?codename|formerly|NASDAQ|Nasdaq|NYSE", short):
            continue
        fitted = _fitted(short, name)
        if fitted and not match["the"]:
            yield Alias(short, fitted, "short form", "global", id_, *span)
        elif (match["quote"] or match["the"]) and short[0].isupper():
            yield Alias(short, name, "definition", "local", id_, *span)
    for match in _KNOWN_AS.finditer(text):
        span = (match.start("other"), match.end("other"))
        yield Alias(match["other"], _bare(match["name"]), "also known as", "global", id_, *span)
    for match in _TICKER.finditer(text):
        span = (match.start("ticker"), match.end("ticker"))
        yield Alias(match["ticker"], _bare(match["name"]), "ticker", "global", id_, *span)
    for match in _PEOPLE.finditer(text):
        group = "full" if match["full"] else "said"
        full = match[group]
        yield Alias(full.split()[-1], full, "person", "local", id_, *match.span(group))


def _codename_aliases(documents: Sequence[Document]) -> Iterator[Alias]:
    texts = {doc.id: doc.text for doc in documents}
    for code, item in codenames(documents).names.items():
        start = texts[item.files[0]].find(code)
        yield Alias(
            code, _bare(item.product), "codename", "global", item.files[0], start, start + len(code)
        )


def alias_graph(documents: Sequence[Document]) -> AliasGraph:
    found = [alias for doc in documents for alias in _found(doc)]
    found += _codename_aliases(documents)
    meanings: dict[tuple[str, str], set[str]] = defaultdict(set)
    for item in found:
        key = item.document if item.scope == "local" else ""
        meanings[(key, item.alias.lower())].add(item.name.lower())
    unclear = {pair for pair, names in meanings.items() if len(names) > 1}
    kept = tuple(
        item
        for item in found
        if ((item.document if item.scope == "local" else ""), item.alias.lower()) not in unclear
    )
    lineage = tuple(
        Alias(match["other"], match["name"], "lineage", "global", doc.id, *match.span("other"))
        for doc in documents
        for match in _LINEAGE.finditer(doc.text)
    )
    ambiguous = tuple(sorted({alias for _, alias in unclear}))
    return AliasGraph(kept, ambiguous, lineage)
