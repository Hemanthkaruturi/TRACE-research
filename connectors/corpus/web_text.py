"""HTML read into blocks (spec 005 FR-1): headings, paragraphs and table rows with their
header, as the office readers give them. EDGAR files 10-K filings as inline-XBRL HTML."""

import re
from html.parser import HTMLParser

from core.retrieval.corpus import Block

_SKIPPED = {"script", "style", "head", "noscript", "template", "ix:header"}
_BLOCKS = {"p", "div", "li", "dd", "dt", "blockquote", "pre", "section", "article", "center"}
_HEADINGS = {f"h{level}": level for level in range(1, 7)}
_HIDDEN = re.compile(r"display\s*:\s*none", re.IGNORECASE)
_SPACE = re.compile(r"\s+")


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[Block] = []
        self.text: list[str] = []
        self.skip: tuple[str, int] | None = None
        # Open tables, innermost last, each with its rows and its open cell's text.
        self.tables: list[list[list[str]]] = []
        self.cells: list[list[str] | None] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.skip:
            if tag == self.skip[0]:
                self.skip = (tag, self.skip[1] + 1)
            return
        if tag in _SKIPPED or _HIDDEN.search(dict(attrs).get("style") or ""):
            self.skip = (tag, 1)
        elif tag == "table":
            self._flush()
            self.tables.append([])
            self.cells.append(None)
        elif tag == "tr" and self.tables:
            self.tables[-1].append([])
        elif tag in {"td", "th"} and self.tables:
            self.cells[-1] = []
        elif tag == "br":
            self._words(" ")
        elif tag in _BLOCKS or tag in _HEADINGS:
            self._flush()

    def handle_endtag(self, tag: str) -> None:
        if self.skip:
            if tag == self.skip[0]:
                count = self.skip[1] - 1
                self.skip = (tag, count) if count else None
            return
        if tag in {"td", "th"} and self.tables and self.cells[-1] is not None:
            cell = _SPACE.sub(" ", "".join(self.cells[-1] or [])).strip()
            if cell and self.tables[-1]:
                self.tables[-1][-1].append(cell)
            self.cells[-1] = None
        elif tag == "table" and self.tables:
            self.cells.pop()
            rows = [row for row in self.tables.pop() if row]
            self.blocks += _table(rows)
        elif tag in _HEADINGS:
            self._flush(_HEADINGS[tag])
        elif tag in _BLOCKS:
            self._flush()

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self._words(data)

    def _words(self, data: str) -> None:
        cell = self.cells[-1] if self.cells else None
        (cell if cell is not None else self.text).append(data)

    def _flush(self, level: int | None = None) -> None:
        text = _SPACE.sub(" ", "".join(self.text)).strip()
        self.text = []
        if text:
            outline = ((0, len(text), level, text),) if level else ()
            self.blocks.append(Block(text, outline=outline))


def _table(rows: list[list[str]]) -> list[Block]:
    """The first row heads every later row, as product_package's tables do."""
    if not rows:
        return []
    header = " | ".join(rows[0])
    return [Block(header), *(Block(" | ".join(row), header) for row in rows[1:])]


def html_blocks(html: str) -> list[Block]:
    reader = _Reader()
    reader.feed(html)
    reader.close()
    reader._flush()
    return reader.blocks
