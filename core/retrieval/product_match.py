"""Whether a unit names the question's product (spec 004 FR-3, S3 + product match), from
product names, codenames and model shorthand found at ingestion."""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from core.retrieval.codenames import CodenameBook
from core.retrieval.context import readable_name

_MODEL = re.compile(r"^([A-Za-z])\w*\s+(\d+)(\s.*)?$")
_MODEL_ROOT = re.compile(r"^[a-z]\w*\s\d+$")


def model_shorthand(products: Iterable[str]) -> dict[str, str]:
    """'Aster 6 Pro' is also written 'A6 Pro': first letter and number, then the rest."""
    shorthand: dict[str, str] = {}
    for product in products:
        match = _MODEL.match(product)
        if match:
            letter, number, rest = match.groups()
            shorthand[f"{letter.upper()}{number}{rest or ''}"] = product
    return shorthand


def _spaced(text: str) -> str:
    """'Aster7' and 'Aster 7' read alike; aliases and units are normalised the same way."""
    return readable_name(text).lower()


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
