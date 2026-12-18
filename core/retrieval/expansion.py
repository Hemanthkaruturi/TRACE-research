"""S9 query expansion built at ingestion (spec 004 FR-3): acronyms defined in the package's
files, model shorthand derived from product names, and a generic attribute vocabulary."""

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from core.retrieval.codenames import CodenameBook

_LONG_THEN_SHORT = re.compile(r"\b((?:[A-Za-z][\w-]*\s){1,5})\(([A-Z][A-Z0-9]{1,6})\)")
_SHORT_THEN_LONG = re.compile(r"\b([A-Z][A-Z0-9]{1,6})\s\(([A-Za-z][\w -]{3,60})\)")
# "GA: general availability. EOS: end of sale." A term opens a line or follows the end of
# a sentence, and its definition runs to the next full stop, semicolon or line end.
_GLOSSARY = re.compile(
    r"(?:^|(?<=[.;]\s))([A-Z][A-Z0-9]{1,6})\s*[:=]\s+([A-Za-z][\w -]{2,60}?)(?=[.;](?:\s|$)|$)",
    re.M,
)
_MODEL = re.compile(r"^([A-Za-z])\w*\s+(\d+)(\s.*)?$")
_MODEL_ROOT = re.compile(r"^[a-z]\w*\s\d+$")


@dataclass(frozen=True)
class Expansion:
    """Groups of terms that name the same thing; a query naming one gains the others."""

    groups: tuple[tuple[str, ...], ...]
    codenames: CodenameBook

    def expand(self, query: str) -> str:
        """Longest terms match first and are masked, so "Aster 7 Pro Max" does not also
        count as "Aster 7 Pro" or "Aster 7"."""
        expanded = self.codenames.expand(query)
        lowered = expanded.lower()
        masked = lowered
        added: list[str] = []
        terms = sorted(
            ((term, group) for group in self.groups for term in group), key=lambda t: -len(t[0])
        )
        for term, group in terms:
            pattern = rf"(?<![\w]){re.escape(term.lower())}(?![\w])"
            if re.search(pattern, masked):
                masked = re.sub(pattern, " ", masked)
                added += [other for other in group if not _mentions(lowered, other)]
        return " ".join([expanded, *dict.fromkeys(added)])


def _mentions(text: str, term: str) -> bool:
    return re.search(rf"(?<![\w]){re.escape(term.lower())}(?![\w])", text) is not None


def _initials_fit(short: str, long: str) -> bool:
    """An acronym fits a long form when the long form's initials start the acronym."""
    initials = "".join(word[0] for word in re.findall(r"[A-Za-z]\w*", long)).lower()
    return len(initials) >= 2 and short.lower().startswith(initials)


def acronyms(texts: Iterable[str]) -> dict[str, str]:
    """Acronyms the files define, kept only when every definition agrees."""
    found: dict[str, set[str]] = defaultdict(set)
    for text in texts:
        pairs = [(m.group(2), m.group(1)) for m in _LONG_THEN_SHORT.finditer(text)]
        pairs += [(m.group(1), m.group(2)) for m in _SHORT_THEN_LONG.finditer(text)]
        pairs += [(m.group(1), m.group(2)) for m in _GLOSSARY.finditer(text)]
        for short, long in pairs:
            # The long form is the longest run of trailing words whose initials fit.
            words = long.split()
            fitting = [
                " ".join(words[-size:]).lower()
                for size in range(len(words), 0, -1)
                if _initials_fit(short, " ".join(words[-size:]))
            ]
            if fitting:
                found[short.upper()].add(fitting[0])
    return {short: next(iter(longs)) for short, longs in found.items() if len(longs) == 1}


def model_shorthand(products: Iterable[str]) -> dict[str, str]:
    """'Aster 6 Pro' is also written 'A6 Pro': first letter and number, then the rest."""
    shorthand: dict[str, str] = {}
    for product in products:
        match = _MODEL.match(product)
        if match:
            letter, number, rest = match.groups()
            shorthand[f"{letter.upper()}{number}{rest or ''}"] = product
    return shorthand


def build_expansion(
    texts: Sequence[str], codenames: CodenameBook, generic: Sequence[Sequence[str]]
) -> Expansion:
    products = {item.product for item in codenames.names.values()}
    groups: list[tuple[str, ...]] = [(long, short) for short, long in acronyms(texts).items()]
    groups += [(product, short) for short, product in model_shorthand(products).items()]
    groups += [tuple(group) for group in generic]
    return Expansion(tuple(groups), codenames)


def _spaced(text: str) -> str:
    """'Aster7' and 'Aster 7' read alike; aliases and units are normalised the same way."""
    return re.sub(r"(?<=[A-Za-z])(?=\d)", " ", text.replace("_", " ")).lower()


@dataclass(frozen=True)
class ProductMatch:
    """Whether a unit names the question's product (+1), only other products (-1), or none (0),
    using the names, codenames and model shorthand known at ingestion."""

    names: tuple[tuple[str, str], ...]

    def products(self, text: str) -> set[str]:
        masked, found = _spaced(text), set()
        for name, product in self.names:
            pattern = rf"(?<![\w]){re.escape(name)}(?![\w])"
            if re.search(pattern, masked):
                masked = re.sub(pattern, " ", masked)
                found.add(product)
        return found

    def score(self, question: str, unit_text: str) -> float:
        asked, named = self.products(question), self.products(unit_text)
        if not asked or not named:
            return 0.0
        return 1.0 if any(_family(a, n) for a in asked for n in named) else -1.0


def _family(first: str, second: str) -> bool:
    """Only a bare family name ('Aster 7') covers its variants; 'Aster 7 Pro' and
    'Aster 7 Pro Max' are different products."""
    a, b = first.split(), second.split()
    root, other = (a, b) if len(a) <= len(b) else (b, a)
    return a == b or (_MODEL_ROOT.match(" ".join(root)) is not None and other[: len(root)] == root)


def product_match(codenames: CodenameBook) -> ProductMatch:
    products = {item.product for item in codenames.names.values()}
    names = {_spaced(product): product for product in products}
    names |= {_spaced(item.code): item.product for item in codenames.names.values()}
    names |= {_spaced(short): product for short, product in model_shorthand(products).items()}
    ordered = sorted(names.items(), key=lambda item: -len(item[0]))
    return ProductMatch(tuple((name, _spaced(product)) for name, product in ordered))
