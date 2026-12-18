"""Read a product-brief package (spec 004 FR-1, FR-9).

The block texts follow the package's reference extractor (`eval/extract.py`) rule for rule, so
the reference parser stays the definition; each table row also keeps its table's header row.
"""

import csv
import json
import logging
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from pathlib import Path
from zipfile import BadZipFile

from docx import Document as WordDocument
from openpyxl import load_workbook
from pptx import Presentation
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from config.sources import ProductPackage
from core.retrieval.corpus import Block, Document
from core.retrieval.product_brief import Evidence, PackageQuestion

LOG = logging.getLogger(__name__)
# What a broken office, PDF, mail or JSON file raises when its parser reads it.
PARSER_FAILURES = (
    BadZipFile,
    PdfReadError,
    KeyError,
    ValueError,
    UnicodeDecodeError,
    OSError,
    AttributeError,
)
_PARAGRAPHS = re.compile(r"\n\s*\n|\n(?=- )")
_MAIL_PARTS = re.compile(r"\n\s*\n|\n(?=- |> )")
_LINES = re.compile(r"\s*\n\s*")
_PDF_LINES = re.compile(r"\n(?=- |\S)")


@dataclass(frozen=True)
class Package:
    entry: ProductPackage
    documents: list[Document]
    blocks: dict[str, list[Block]]
    failures: dict[str, int]
    failed_files: list[str]
    questions: list[PackageQuestion] = field(default_factory=list)
    questions_sha256: str = ""


def _rows(rows: Iterable[list[str]]) -> list[Block]:
    """A table: its first row is the header of every later row."""
    blocks: list[Block] = []
    header: str | None = None
    for cells in rows:
        text = " | ".join(cells)
        blocks.append(Block(text, header))
        header = text if header is None else header
    return blocks


def _paragraphs(text: str, pattern: re.Pattern[str]) -> list[Block]:
    return [Block(part) for part in pattern.split(text) if part.strip()]


def _docx(path: Path) -> list[Block]:
    document = WordDocument(str(path))
    blocks = [Block(p.text) for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        blocks += _rows([cell.text for cell in row.cells] for row in table.rows)
    return blocks


def _pptx(path: Path) -> list[Block]:
    blocks: list[Block] = []
    for slide in Presentation(str(path)).slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                paragraphs = shape.text_frame.paragraphs
                blocks += [Block(p.text) for p in paragraphs if p.text.strip()]
            if shape.has_table:
                rows = shape.table.rows
                blocks += _rows([cell.text for cell in row.cells] for row in rows)
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame
            blocks.append(Block(notes.text if notes is not None else ""))
    return blocks


def _xlsx(path: Path) -> list[Block]:
    blocks: list[Block] = []
    for sheet in load_workbook(path, read_only=True).worksheets:
        rows = sheet.iter_rows(values_only=True)
        blocks += _rows(["" if value is None else str(value) for value in row] for row in rows)
    return blocks


def _pdf(path: Path, pages: bool) -> list[Block]:
    texts = [page.extract_text() or "" for page in PdfReader(path).pages]
    if pages:
        # One unit per page: PDF tables come out one cell per line, so lines join in order.
        return [Block(_LINES.sub(" ", text)) for text in texts]
    return [Block(line) for text in texts for line in _PDF_LINES.split(text) if line.strip()]


def _csv(path: Path) -> list[Block]:
    with path.open(newline="") as handle:
        rows = list(csv.reader(handle))
    blocks: list[Block] = []
    for number, row in enumerate(rows):
        blocks.append(Block(",".join(row), ",".join(rows[0]) if number else None))
    return blocks


def _json(path: Path) -> list[Block]:
    # One unit per message, as the package's extract.py reads it: packing messages together
    # buried each fact among unrelated chatter. The channel is indexed with every message.
    export = json.loads(path.read_text())
    channel = str(export.get("channel", ""))
    return [Block(f"{m['ts']} {m['user']}: {m['text']}", channel) for m in export["messages"]]


def _eml(path: Path) -> list[Block]:
    with path.open("rb") as handle:
        message = BytesParser(policy=policy.default).parse(handle)
    body = message.get_body(preferencelist=("plain",))
    if body is None:
        raise ValueError("email has no plain-text body")
    head = f"Subject: {message['subject']} Date: {message['date']} From: {message['from']}"
    return [Block(head), *_paragraphs(body.get_content(), _MAIL_PARTS)]


_READERS = {
    ".docx": _docx,
    ".pptx": _pptx,
    ".xlsx": _xlsx,
    ".csv": _csv,
    ".json": _json,
    ".eml": _eml,
}


def file_blocks(path: Path, pdf_pages: bool = True) -> list[Block]:
    """The reference extractor's units for one file, each with its table header if any."""
    suffix = path.suffix.lower()
    reader = _READERS.get(suffix)
    if suffix == ".pdf":
        blocks = _pdf(path, pdf_pages)
    elif reader:
        blocks = reader(path)
    else:
        blocks = _paragraphs(path.read_text(encoding="utf-8"), _PARAGRAPHS)
    return [Block(b.text.strip(), b.header) for b in blocks if b.text.strip()]


def corpus_hash(folder: Path) -> str:
    digest = sha256()
    for path in sorted(folder.iterdir()):
        digest.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def read_questions(path: Path) -> list[PackageQuestion]:
    questions = []
    for line in path.read_text().splitlines():
        raw = json.loads(line)
        questions.append(
            PackageQuestion(
                raw["qid"],
                raw["category"],
                raw["question"],
                raw["question_paraphrase"],
                raw["answerable"],
                tuple(
                    Evidence(
                        frozenset(item["files"]),
                        item["anchor"],
                        item["value"],
                        item["status"],
                        item.get("canon"),
                    )
                    for item in raw["evidence"]
                ),
                frozenset(raw["must_not"]),
            )
        )
    return questions


def read_package(root: Path, entry: ProductPackage) -> Package:
    """Only `corpus/` is indexed; `eval/` and the README hold the answers."""
    folder = root / entry.folder / "corpus"
    found = corpus_hash(folder)
    if found != entry.corpus_sha256:
        raise ValueError(
            f"{entry.name} corpus hash {found[:12]} does not match the register's "
            f"{entry.corpus_sha256[:12]}; regenerate it or register the new version"
        )
    documents, blocks, failed = [], {}, []
    failures: Counter[str] = Counter()
    for path in sorted(folder.iterdir()):
        kind = path.suffix.lower().lstrip(".")
        try:
            parts = file_blocks(path, entry.pdf_pages)
        except PARSER_FAILURES as error:
            LOG.warning("%s could not be read: %s", path.name, type(error).__name__)
            failures[kind] += 1
            failed.append(path.name)
            continue
        blocks[path.name] = parts
        documents.append(Document(path.name, path.name, kind, "\n\n".join(b.text for b in parts)))
    path = root / entry.folder / "eval" / "questions.jsonl"
    digest = sha256(path.read_bytes()).hexdigest()
    return Package(entry, documents, blocks, dict(failures), failed, read_questions(path), digest)
