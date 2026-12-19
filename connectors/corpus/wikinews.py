"""English Wikinews from its pinned pages-articles dump (spec 005 FR-1, FR-13; RFC-0006 §7).

Only published main-namespace articles with a dated byline are read; articles dated on a day
the copyright page gives no licence for are excluded. The domain has no dataset questions:
its questions are blind ones (FR-7)."""

import bz2
import re
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from xml.etree.ElementTree import Element, iterparse

from config.domains import REGISTER
from connectors.corpus.domain_sources import Domain, fetch_source, plain_document

NAME = "English Wikinews"
# The copyright page states no licence for articles published on these days (RFC-0006 §7).
NO_LICENCE_DAYS = (date(2005, 9, 25), date(2024, 12, 16))
# Sections after the story: citations, links and navigation, not article text.
_TRAILING = re.compile(
    r"^=+\s*(sources?|references|external links|related news|related stories|see also|"
    r"sister links)\s*=+\s*$",
    re.I | re.M,
)
_DATE = re.compile(r"\{\{\s*date\s*\|\s*([^}|]+?)\s*\}\}", re.I)
_PUBLISHED = re.compile(r"\{\{\s*(publish|archived)\s*[|}]", re.I)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_REF = re.compile(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", re.S | re.I)
_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
_TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
_TABLE = re.compile(r"\{\|(?:(?!\{\|).)*?\|\}", re.S)
_LINK = re.compile(r"\[\[([^\[\]|]*)(?:\|([^\[\]]*))?\]\]")
_EXTERNAL = re.compile(r"\[https?://[^\s\]]+(?:\s+([^\]]*))?\]")
_HEADING = re.compile(r"^(=+)\s*(.*?)\s*\1\s*$", re.M)
_DROPPED_LINKS = ("file:", "image:", "category:", "media:")
_LANGUAGE = re.compile(r"^[a-z]{2,3}(-[a-z]+)?:")


# Templates that carry article text: links keep their label, quotes keep the quote.
_LINK_TEMPLATES = frozenset({"w", "wikipedia", "wikipediapar", "wikt"})
_QUOTE_TEMPLATES = frozenset({"cquote", "quote", "quoteleft", "quoteright", "translated quote"})


def _template(match: re.Match[str]) -> str:
    name, *args = match.group(0)[2:-2].split("|")
    positional = [arg.strip() for arg in args if "=" not in arg]
    kind = name.strip().lower()
    if kind in _LINK_TEMPLATES and positional:
        return positional[1] if len(positional) > 1 else positional[0].split(":")[-1]
    if kind in _QUOTE_TEMPLATES and positional:
        return positional[-1] if kind == "translated quote" else positional[0]
    return ""


def _removed(_: re.Match[str]) -> str:
    return ""


def _link(match: re.Match[str]) -> str:
    target, label = match.group(1).strip(), match.group(2)
    lowered = target.lower()
    if lowered.startswith(_DROPPED_LINKS):
        return ""
    if label is not None:
        return label
    if _LANGUAGE.match(lowered) and not lowered.startswith("w:"):
        return ""  # an interlanguage link, not text
    return target.split(":")[-1]


def _until_stable(
    pattern: re.Pattern[str], replace: Callable[[re.Match[str]], str], text: str
) -> str:
    """Innermost constructs first, so nested templates, tables and links all go."""
    while True:
        changed = pattern.sub(replace, text)
        if changed == text:
            return text
        text = changed


def wiki_text(markup: str) -> str:
    """Article text from wikitext: paragraphs and headings separated by blank lines, with
    templates, references, tables, files and markup removed and link labels kept."""
    trailing = _TRAILING.search(markup)
    text = markup[: trailing.start()] if trailing else markup
    text = _REF.sub("", _COMMENT.sub("", text))
    text = _until_stable(_TEMPLATE, _template, text)
    text = _until_stable(_TABLE, _removed, text)
    text = _EXTERNAL.sub(lambda m: m.group(1) or "", text)
    text = _until_stable(_LINK, _link, text)
    text = _TAG.sub("", text).replace("'''", "").replace("''", "")
    text = re.sub(r"__[A-Z]+__", "", text)
    text = _HEADING.sub(lambda m: f"\n{m.group(2)}\n", text)
    lines = [re.sub(r"^[*#:;]+\s*", "", line).strip() for line in text.splitlines()]
    paragraphs: list[str] = []
    current: list[str] = []
    for line in [*lines, ""]:
        if line:
            current.append(line)
        elif current:
            paragraphs.append(" ".join(current))
            current = []
    return "\n\n".join(paragraphs)


def published_on(markup: str) -> date | None:
    found = _DATE.search(markup)
    if found is None:
        return None
    try:
        return datetime.strptime(found.group(1), "%B %d, %Y").date()
    except ValueError:
        return None


def _field(page: Element, path: str) -> str:
    found = page.find(path)
    return "" if found is None or found.text is None else found.text


def read_dump(path: Path) -> Domain:
    domain = Domain(NAME, [], {}, [])
    with bz2.open(path) as dump:
        for _, page in iterparse(dump):  # noqa: S314 -- sha256-pinned Wikimedia dump; expat >= 2.4 limits entity expansion
            if not page.tag.endswith("}page"):
                continue
            space = page.tag[: -len("page")]
            if _field(page, f"{space}ns") == "0" and page.find(f"{space}redirect") is None:
                _article(page, space, domain)
            page.clear()
    return domain


def _article(page: Element, space: str, domain: Domain) -> None:
    page_id = _field(page, f"{space}id")
    markup = _field(page, f"{space}revision/{space}text")
    published = published_on(markup)
    reason = (
        "not published"
        if not _PUBLISHED.search(markup)
        else "no date"
        if published is None
        else "no licence stated for its day"
        if published in NO_LICENCE_DAYS
        else ""
    )
    if reason:
        domain.documents_excluded[page_id] = reason
        return
    text = wiki_text(markup)
    if not text:
        domain.parse_failures["wikitext"] += 1
        return
    plain_document(page_id, _field(page, f"{space}title"), text, domain)


def wikinews(cache: Path) -> Domain:
    (asset, _), *_ = next(entry for entry in REGISTER if entry.name == NAME).assets
    return read_dump(fetch_source(NAME, asset, cache))
