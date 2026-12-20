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
from functools import cached_property

from core.retrieval.codenames import Codename, CodenameBook, codenames
from core.retrieval.corpus import Document

# A capitalised word; a dot only inside it ("U.S"), so a name never runs past a sentence end.
_WORD = r"[A-Z](?:[\w&'/-]|\.(?=[A-Z]))*"
# Link words inside a name: "Office of the Comptroller of the Currency", "Centre for Excellence
# in HIV/AIDS". A name is the whole capitalised phrase, not its last words (G1 amendment).
_LINK = r"(?:of(?: the)?|and|for(?: the)?|in|de|&)"
_SUFFIX = r"(?:,? (?:Inc|LLC|Ltd|Corp|Corporation|Co|plc|L\.P|N\.A|S\.A|AG|GmbH)\.?)?"
_NAME = rf"{_WORD}(?:(?: {_LINK})* (?:{_WORD}|\d[\w-]*)){{0,8}}{_SUFFIX}"
_BRACKET = re.compile(
    rf"(?<![\w/&'.-])(?P<name>{_NAME}) \((?P<the>the |hereinafter (?:referred to as )?(?:the )?)?"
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


_NAME_SUFFIXES = frozenset({"Jr", "Sr", "II", "III", "IV"})
_DETERMINERS = frozenset({"the", "a", "an", "any", "such", "each", "its", "their"})
# Words a phrase ends a noun phrase with when it starts a name: what comes before a name.
_BOUNDARY = frozenset(
    [
        "of",
        "in",
        "to",
        "into",
        "with",
        "under",
        "by",
        "between",
        "among",
        "and",
        "or",
        "from",
        "for",
        "at",
        "on",
        "as",
        "than",
        "upon",
        "against",
        "including",
        "pursuant",
        "hereby",
    ]
)
# Words that name a role, a part of a document or an institution in general, never one thing:
# a name made only of these is a description ("the Company", "Section 8", "Harvard University").
_GENERIC = frozenset(
    [
        "agreement",
        "company",
        "corporation",
        "party",
        "parties",
        "parent",
        "purchaser",
        "buyer",
        "seller",
        "merger",
        "transaction",
        "transactions",
        "section",
        "clause",
        "article",
        "schedule",
        "exhibit",
        "annex",
        "appendix",
        "form",
        "date",
        "time",
        "period",
        "board",
        "directors",
        "taxes",
        "shares",
        "stock",
        "university",
        "office",
        "times",
        "rights",
        "vote",
        "department",
        "ministry",
        "council",
        "committee",
        "court",
        "journal",
        "report",
        "textbook",
        "news",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
    ]
)
# Capitalised words that start a sentence, not a name.
_FUNCTION = frozenset(
    [
        "a",
        "an",
        "the",
        "as",
        "when",
        "if",
        "but",
        "while",
        "after",
        "before",
        "in",
        "on",
        "at",
        "this",
        "that",
    ]
)
_TITLE_CASE = re.compile(r"[A-Z0-9][\w&'./-]*(?: (?:[A-Z0-9][\w&'./-]*|of|and|for|the|in|&))*")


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

    @cached_property
    def _book(self) -> CodenameBook:
        """The expansion name list, built once per graph (spec 006 FR-1)."""
        names = {
            item.alias: Codename(item.alias, item.name, (item.document,))
            for item in self.aliases
            if item.scope == "global" and item.alias.lower() not in self.ambiguous
        }
        return CodenameBook(names, ())

    def expand(self, query: str) -> str:
        """The query with the other names of everything it names, as S6 expands codenames."""
        return self._book.expand(query)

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
    if not initials or not short:
        return False  # a name or short form with no capital initial cannot be an acronym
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


def _words_before(text: str, start: int) -> list[str]:
    """The last few words and marks before start, nearest last."""
    return re.findall(r"[\w'’-]+|[^\w\s]", text[max(0, start - 80) : start])


def _generic(name: str) -> bool:
    """A name made only of generic words, numbers, codes and single letters."""
    words = [
        w
        for w in re.findall(r"[\w'-]+", name)
        if w.lower() not in {"of", "the", "and", "for", "in"}
    ]
    return all(w.lower() in _GENERIC or len(w) == 1 or any(c.isdigit() for c in w) for w in words)


def _whole_phrase(text: str, start: int) -> bool:
    """The name starts its noun phrase: after a mark, a preposition or conjunction, or "the"
    after one. Not after "a", "this", "such", a lowercase modifier, or a list of names."""
    before = _words_before(text, start)
    if before and before[-1].lower() == "the":
        before = before[:-1]
    if not before:
        return True
    last = before[-1]
    if last == "," and len(before) > 1 and before[-2][:1].isupper():
        return False  # a list of names: "Registration, Evaluation, Authorization and ..."
    if not last[0].isalnum():
        return True
    return last.lower() in _BOUNDARY


def _quoted_terms(text: str) -> set[str]:
    """Capitalised phrases the document writes in quotes: its defined terms."""
    return {term.lower() for term in re.findall(r"[\"“]([A-Z][^\"”\n]{0,60})[\"”]", text)}


def _heads_a_larger_phrase(text: str, start: int) -> bool:
    """A name after "of" (past any article), or after a closing mark, is part of a larger
    phrase or a fragment: the bracket defines that phrase, not the name ("the Ohio General
    Corporation Law of the State of Ohio (the "OGCL")"). G1 fix round, 2026-12-20."""
    before = _words_before(text, start)
    while before and before[-1].lower() in _DETERMINERS:
        before = before[:-1]
    return bool(before) and (before[-1].lower() == "of" or before[-1] in {".", ")", "]"})


def _defined_name(text: str, match: re.Match[str], short: str, terms: set[str]) -> str:
    """The name a defined term X (the "Y") stands for, or "" when X is not a name: a name the
    document itself defines in quotes ("Effective Time") is a term, not a thing (G1 amendment)."""
    name = _bare(match["name"])
    first = name.split()[0]
    if first.lower() in _FUNCTION:
        return ""  # a sentence-initial "A", "This" or "As" the name took in: a description
    if name.lower() in terms:
        return ""
    if not _TITLE_CASE.fullmatch(short) or not _whole_phrase(text, match.start("name")):
        return ""
    if _heads_a_larger_phrase(text, match.start("name")):
        return ""
    name_words = set(name.lower().split())
    if _generic(name) or name.lower() == short.lower() or name_words < set(short.lower().split()):
        return ""
    return name


def _person(text: str, match: re.Match[str], group: str) -> Alias | None:
    """A surname for a full name, when the name is the whole capitalised run on both sides."""
    full, start, end = match[group], match.start(group), match.end(group)
    words = full.split()
    if re.match(r"-|\s[A-Z]", text[end : end + 2]) or words[0].lower() in _FUNCTION:
        return None
    if group == "said":
        before = _words_before(text, start)
        if before and (before[-1][:1].isupper() or before[-1].lower() in {"the", "a", "an", "of"}):
            return None
    if words[-1] in _NAME_SUFFIXES and len(words) < 3:
        return None  # "Bush Jr": the suffix is not a surname, and no surname is left
    surname = words[-2] if words[-1] in _NAME_SUFFIXES else words[-1]
    if surname.lower() in _GENERIC or re.search(
        rf"(?<![\w-]){re.escape(surname.lower())}(?![\w-])", text
    ):
        # A surname the same document also writes in lowercase is a common word ("Foreign
        # Minister", "Record Federal Deficit"): G1 fix round, 2026-12-20.
        return None
    return Alias(surname, full, "person", "local", "", start, end)


def _found(doc: Document) -> Iterator[Alias]:
    text, id_ = doc.text, doc.id
    terms = _quoted_terms(text)
    for match in _BRACKET.finditer(text):
        name, short = _bare(match["name"]), match["short"].strip()
        span = (match.start("short"), match.end("short"))
        if re.match(r"(?:working )?codename|formerly|NASDAQ|Nasdaq|NYSE", short):
            continue
        fitted = _fitted(short, name)
        if fitted and not match["the"]:
            yield Alias(short, fitted, "short form", "global", id_, *span)
        elif (match["quote"] or match["the"]) and short[0].isupper():
            # Defined terms are document-scoped (G1 amendment, 2026-12-19); an acronym that
            # fits its name keeps the fitted name, as a short form would.
            defined = fitted or _defined_name(text, match, short, terms)
            if defined:
                yield Alias(short, defined, "definition", "local", id_, *span)
    for match in _KNOWN_AS.finditer(text):
        span = (match.start("other"), match.end("other"))
        yield Alias(match["other"], _bare(match["name"]), "also known as", "global", id_, *span)
    for match in _TICKER.finditer(text):
        span = (match.start("ticker"), match.end("ticker"))
        yield Alias(match["ticker"], _bare(match["name"]), "ticker", "global", id_, *span)
    for match in _PEOPLE.finditer(text):
        person = _person(text, match, "full" if match["full"] else "said")
        if person:
            yield Alias(person.alias, person.name, "person", "local", id_, person.start, person.end)


def _codename_aliases(documents: Sequence[Document]) -> Iterator[Alias]:
    texts = {doc.id: doc.text for doc in documents}
    for code, item in codenames(documents).names.items():
        start = texts[item.files[0]].find(code)
        yield Alias(
            code,
            _bare(item.product) + item.group,
            "codename",
            "global",
            item.files[0],
            start,
            start + len(code),
        )


def _not_a_defined_term(found: list[Alias]) -> list[Alias]:
    """Drop definitions whose name is itself a term the same document defines: "the Effective
    Time" in a contract is a term, not a name (G1 amendment)."""
    terms = {(a.document, a.alias.lower()) for a in found if a.kind == "definition"}
    return [a for a in found if a.kind != "definition" or (a.document, a.name.lower()) not in terms]


def alias_graph(documents: Sequence[Document]) -> AliasGraph:
    found = _not_a_defined_term([alias for doc in documents for alias in _found(doc)])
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
