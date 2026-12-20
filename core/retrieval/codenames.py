"""Codename dictionary built from a package's own text, and BM25 query expansion (FR-3)."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property

from core.retrieval.corpus import Document

_NAME = r"(?<![\w.])[A-Z][\w]*(?: (?:[A-Z][\w]*|\d+)){0,4}"
_CODE = r"[A-Z][A-Za-z]*\d*|K\d"
_STATED = re.compile(
    rf"(?P<product>{_NAME})(?P<group> family| lineup| line)? "
    rf"\((?:working )?codename (?P<code>{_CODE})\)"
)
_GROUP = re.compile(rf"(?:together|collectively)[^.]*?\bproject (?P<code>{_CODE})", re.IGNORECASE)
_VARIANT = re.compile(r"\b(?P<code>K\d) \((?P<variant>[A-Za-z ]+)\)")
_FAMILY = re.compile(rf"\b(?P<code>{_CODE}) is the \d{{4}} \w+ family")
_SENTENCE = re.compile(r"[^.?!]*codenames?[^.?!]*[.?!]?", re.IGNORECASE)
# A group statement ("Together they are Project Kestrel") names the products just before it.
_GROUP_WINDOW = 300
# Words that show a matched phrase is a document title rather than a product name.
_NOT_PRODUCT = frozenset({"Requirements", "PRD", "Brief", "Product"})


@dataclass(frozen=True)
class Codename:
    code: str
    product: str
    files: tuple[str, ...]
    # " family", " lineup" or " line" where the codename names a whole group of products
    # (G1 fix round, 2026-12-20): the alias graph names the group, not its first member.
    group: str = ""


@dataclass(frozen=True)
class CodenameBook:
    names: dict[str, Codename]
    unparsed: tuple[tuple[str, str], ...]

    @cached_property
    def _patterns(
        self,
    ) -> tuple[
        tuple[tuple[Codename, re.Pattern[str]], ...], tuple[tuple[Codename, re.Pattern[str]], ...]
    ]:
        """Each product's and codename's pattern, compiled once: a book with thousands of
        names (NQ's alias graph) would otherwise recompile them on every query."""
        products = sorted(self.names.values(), key=lambda item: -len(item.product))
        return (
            tuple(
                (item, re.compile(rf"(?<![\w]){re.escape(item.product)}(?![\w])", re.IGNORECASE))
                for item in products
            ),
            tuple(
                (item, re.compile(rf"(?<![\w]){re.escape(item.code.lower())}(?![\w])"))
                for item in self.names.values()
            ),
        )

    def expand(self, query: str) -> str:
        """Append the codenames of products the query names, and the products of its codenames."""
        lowered = query.lower()
        added: list[str] = []
        named = query
        by_product, by_code = self._patterns
        for item, pattern in by_product:
            if pattern.search(named):
                added.append(item.code)
                named = pattern.sub(" ", named)
        for item, pattern in by_code:
            if pattern.search(lowered):
                added.append(item.product)
        fresh = [term for term in dict.fromkeys(added) if term.lower() not in lowered]
        return " ".join([query, *fresh])


def _table_pairs(text: str) -> list[tuple[str, str, str]]:
    pairs: list[tuple[str, str, str]] = []
    columns: tuple[int, int] | None = None
    width = 0
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if "Codename" in cells and "Product" in cells:
            columns = (cells.index("Product"), cells.index("Codename"))
            width = len(cells)
            continue
        if not line.strip():
            continue
        if columns is None or len(cells) != width:
            columns = None
            continue
        product, code = cells[columns[0]], cells[columns[1]]
        if product and re.fullmatch(_CODE, code):
            first = product.split(" / ")[0]
            group = " family" if first.endswith(" family") else ""
            pairs.append((code, first.removesuffix(" family"), group))
    return pairs


def _pairs(text: str, families: Mapping[str, str]) -> list[tuple[str, str, str]]:
    found = [
        (match["code"], match["product"], match["group"] or "")
        for match in _STATED.finditer(text)
        if not _NOT_PRODUCT & set(match["product"].split())
    ]
    for match in _GROUP.finditer(text):
        window = text[max(0, match.start() - _GROUP_WINDOW) : match.start()]
        shared = _common_prefix([named["product"] for named in _STATED.finditer(window)])
        if shared:
            # A codename shared by several products names their family.
            found.append((match["code"], shared, " family"))
    for match in _FAMILY.finditer(text):
        family = families.get(match["code"])
        if family is None:
            continue
        for variant in _VARIANT.finditer(text):
            name = variant["variant"].strip()
            product = family if name.lower() == "base" else f"{family} {name}"
            found.append((variant["code"], product, ""))
    return found + _table_pairs(text)


def _common_prefix(products: Sequence[str]) -> str:
    if len(products) < 2:
        return ""
    words = [product.split() for product in products]
    shared: list[str] = []
    for column in zip(*words, strict=False):  # shortest name bounds the prefix
        if len(set(column)) > 1:
            break
        shared.append(column[0])
    return " ".join(shared)


def codenames(documents: Sequence[Document]) -> CodenameBook:
    """Two passes: direct statements first, then variants of families found in the first."""
    names: dict[str, Codename] = {}

    def record(pairs: list[tuple[str, str, str]], file: str) -> None:
        for code, product, group in pairs:
            known = names.get(code)
            if known is None:
                names[code] = Codename(code, product, (file,), group)
            elif known.product == product and file not in known.files:
                names[code] = Codename(code, product, (*known.files, file), known.group or group)

    for doc in documents:
        record(_pairs(doc.text, {}), doc.id)
    families = {code: item.product for code, item in names.items()}
    for doc in documents:
        record(_pairs(doc.text, families), doc.id)
    unparsed = tuple(
        (doc.id, sentence.strip())
        for doc in documents
        for line in doc.text.splitlines()
        if "|" not in line  # table cells are labels, not statements
        for sentence in _SENTENCE.findall(line)
        if not any(code in sentence for code in names)
    )
    return CodenameBook(names, unparsed)
