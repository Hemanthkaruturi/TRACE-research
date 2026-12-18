"""Document context for units (spec 004 FR-3): one rule for every document, package file or
haystack page, so that neither is favoured."""

import re
from collections.abc import Mapping, Sequence

from core.retrieval.corpus import Block, Document, Frame

# A heading: start and end offsets, level (1 is the top) and text.
type Heading = tuple[int, int, int, str]
_MARKDOWN = re.compile(r"(?m)^(#{1,6})[ \t]+(\S.*?)[ \t#]*$")
_CONFLUENCE = re.compile(r"(?m)^h([1-6])\.[ \t]+(\S.*?)[ \t]*$")
_FILE_NAME = re.compile(r"\.(?:pdf|docx?|pptx?|xlsx?|csv|md|txt|json|eml|html?)$", re.IGNORECASE)
# Headings kept above a unit; deeper paths add words but rarely the product.
DEPTH = 3
# Characters allowed between two headings that open a unit: the blank line between blocks.
_GAP = 2


def readable_name(text: str) -> str:
    """'Aster6_Product_Brief' reads 'Aster 6 Product Brief': underscores become spaces and a
    number is split from the letters before it."""
    return re.sub(r"(?<=[A-Za-z])(?=\d)", " ", text.replace("_", " "))


def readable_title(source: Document) -> str:
    """A connector page's title as given; an uploaded file's name split into words. A dataset
    with no title field gives "" (its loader never puts an ID in the title, spec 005 FR-2)."""
    if _FILE_NAME.search(source.title):
        return readable_name(_FILE_NAME.sub("", source.title))
    return source.title


def text_outline(text: str) -> tuple[Heading, ...]:
    """Markdown '#' and Confluence 'hN.' headings, by offset."""
    found = [(m.start(), m.end(), len(m.group(1)), m.group(2)) for m in _MARKDOWN.finditer(text)]
    found += [(m.start(), m.end(), int(m.group(1)), m.group(2)) for m in _CONFLUENCE.finditer(text)]
    return tuple(sorted(found))


def block_outline(blocks: Sequence[Block]) -> tuple[Heading, ...]:
    """The headings parsers marked in a file's blocks, at their offsets in the document text
    (blocks joined by blank lines, as `table_units` lays them out)."""
    found: list[Heading] = []
    position = 0
    for block in blocks:
        found += [
            (position + begin, position + end, level, text)
            for begin, end, level, text in block.outline
        ]
        position += len(block.text) + 2
    return tuple(found)


def heading_path(outline: Sequence[Heading], start: int) -> list[str]:
    """The headings above a unit starting at start, outermost first; a heading closes every
    one at its own level or deeper. Headings that open the unit, one straight after another
    ("Appendix A", then "Specifications"), join the path too."""
    stack: list[tuple[int, str]] = []
    reach = start
    for begin, end, level, text in outline:
        if begin > reach:
            break
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, text))
        if begin >= start:
            reach = end + _GAP
    return [text for _, text in stack[-DEPTH:]]


def title_frame(source: Document, _start: int) -> str:
    return readable_title(source)


def no_frame(_source: Document, _start: int) -> str:
    """No context: S1 and C1 index the unit's text alone (spec 005 FR-4)."""
    return ""


def heading_frame(outlines: Mapping[str, Sequence[Heading]]) -> Frame:
    """The readable title, then the heading path above the unit where the document has one."""

    def frame(source: Document, start: int) -> str:
        path = heading_path(outlines.get(source.id, ()), start)
        return "\n".join([readable_title(source), *([" > ".join(path)] if path else [])])

    return frame
