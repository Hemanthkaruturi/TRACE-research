"""G1 alias ratings (RFC-0006 §7, amended 2026-12-19): Opus rates each domain's sheet in a
fresh session given only the sheet and the rating guide. H1 rates 15 of its aliases without
seeing Opus's answers; Opus's ratings stand at 14 of 15 agreement, otherwise H1 rates the
whole sheet and H1's ratings stand."""

import csv
from collections.abc import Callable
from pathlib import Path

from config.confirmation import SEED, SPOT_AGREEMENT, SPOT_CHECKER, SPOT_CHECKS
from connectors.corpus.sheets import write_sheet
from connectors.llm.claude_code import Session, json_answer
from core.retrieval.alias_gate import DomainPrecision, alias_precision
from core.retrieval.corpus import stable_order

ANSWER = "correct (yes or no)"
NOTE = "note"
_SHOWN = ("alias", "name", "kind", "document", "context")
GUIDE = (
    'Mark "yes" only if both names refer to exactly the same thing in that document\'s context.',
    'Mark "no" for:',
    '- a cut-off name ("Issuer" -> "A");',
    "- a part or a related thing rather than the same thing "
    '("K3 displays" is not "Aster Pro Max");',
    '- a generic word ("Agreement", "Company").',
    'Definitions ("the Company") are judged only within their own document.',
    'Persons: "yes" only if the short form clearly means that person in the document.',
    'If unsure, mark "no" and add a note.',
)
Grader = Callable[[str, str], Session]


def read_sheet(path: Path) -> list[dict[str, str]]:
    """A sheet's rows, below any # guide lines."""
    lines = path.read_text().splitlines(keepends=True)
    while lines and lines[0].startswith("#"):
        lines.pop(0)
    return list(csv.DictReader(lines))


def _answer(value: str, path: Path, line: int) -> bool:
    answer = value.strip().lower()
    if answer not in {"yes", "no"}:
        raise ValueError(f"{path.name} row {line}: answer yes or no, not {value!r}")
    return answer == "yes"


def opus_sheet(sheet: Path) -> Path:
    return sheet.with_name(f"{sheet.stem}--opus.csv")


def check_sheet(sheet: Path, full: bool = False) -> Path:
    return sheet.with_name(f"{sheet.stem}--{SPOT_CHECKER}{'-full' if full else ''}.csv")


def rating_prompt(rows: list[dict[str, str]]) -> str:
    """The sheet and the guide, nothing else."""
    lines = [
        "You are rating aliases that a program extracted from documents. Each row gives an "
        "alias, the full name the program says it stands for, the alias kind, the document, "
        "and the text around it.",
        "",
        "Rating guide:",
        *GUIDE,
        "",
        "Reply with only a JSON array with one object per row, in row order: "
        '{"row": <number>, "answer": "yes" or "no", "note": "<short reason, may be empty>"}.',
        "",
    ]
    for number, row in enumerate(rows, 1):
        lines.append(f"Row {number}")
        lines += [f"  {key}: {row[key]}" for key in _SHOWN]
    return "\n".join(lines) + "\n"


def rate_with_opus(sheet: Path, grader: Grader) -> Path:
    """Opus's answers, one per row, written beside the sheet; never re-run once written."""
    path = opus_sheet(sheet)
    if path.exists():
        return path
    rows = read_sheet(sheet)
    session = grader(rating_prompt(rows), f"g1-{sheet.stem}")
    answers = json_answer(session.text)
    if not isinstance(answers, list) or [a.get("row") for a in answers] != list(
        range(1, len(rows) + 1)
    ):
        raise ValueError(f"{sheet.name}: Opus did not answer every row once, in order")
    header = (*rows[0], NOTE)
    values = [
        [*{**row, ANSWER: str(a["answer"])}.values(), str(a.get("note", ""))]
        for row, a in zip(rows, answers, strict=True)
    ]
    write_sheet(path, header, values)
    return path


def _guided(path: Path) -> None:
    path.write_text("".join(f"# {line}\n" for line in GUIDE) + path.read_text())


def give_to_checker(sheet: Path, full: bool = False) -> Path:
    """H1's blank copy: 15 seeded rows, or every row when Opus fell short; never Opus's
    answers, and never overwritten."""
    path = check_sheet(sheet, full)
    if path.exists():
        return path
    rows = read_sheet(sheet)
    if not full:
        order = sorted(range(len(rows)), key=lambda i: stable_order(SEED, f"h1:{sheet.stem}:{i}"))
        rows = [rows[i] for i in sorted(order[:SPOT_CHECKS])]
    write_sheet(path, (*rows[0], NOTE), [[*row.values(), ""] for row in rows])
    _guided(path)
    return path


def _answers(path: Path) -> dict[tuple[str, str, str], bool]:
    return {
        (row["alias"], row["document"], row["context"]): _answer(row[ANSWER], path, line)
        for line, row in enumerate(read_sheet(path), 2)
    }


def agreement(sheet: Path) -> tuple[int, int]:
    """How many of H1's checked aliases Opus answered the same way."""
    opus, checked = _answers(opus_sheet(sheet)), _answers(check_sheet(sheet))
    return sum(opus[key] == answer for key, answer in checked.items()), len(checked)


def settled_precision(sheet: Path) -> tuple[DomainPrecision, str]:
    """Precision from Opus's ratings when they stand, else from H1's full rating; and whose."""
    agreed, checked = agreement(sheet)
    rater = "Opus" if agreed >= SPOT_AGREEMENT else SPOT_CHECKER
    path = opus_sheet(sheet) if rater == "Opus" else check_sheet(sheet, full=True)
    rows = read_sheet(path)
    ratings = [(row["kind"], _answer(row[ANSWER], path, line)) for line, row in enumerate(rows, 2)]
    return alias_precision(ratings), f"{rater} (agreement {agreed} of {checked})"
