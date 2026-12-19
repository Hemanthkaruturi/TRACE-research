"""G1 alias ratings (RFC-0006 §7): L1 and L2 each rate a copy of a domain's alias sheet on
their own, then settle their disagreements together on one settlement sheet."""

import csv
from pathlib import Path

from config.confirmation import LABELLERS
from connectors.corpus.sheets import write_sheet
from core.retrieval.alias_gate import DomainPrecision, alias_precision

ANSWER = "correct (yes or no)"
SETTLED = "settled (yes or no)"
NOTE = "note"
_KEY = ("alias", "name", "kind", "scope", "document", "context")
# At the top of every rater copy and settlement sheet (Hemanth, 2026-12-19).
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
    "Rate on your own copy. Don't discuss until both are done.",
)


def _guided(path: Path) -> None:
    """Put the rating guide above the sheet's header, as # lines."""
    path.write_text("".join(f"# {line}\n" for line in GUIDE) + path.read_text())


def read_sheet(path: Path) -> list[dict[str, str]]:
    """A sheet's rows, below the guide lines."""
    lines = path.read_text().splitlines(keepends=True)
    while lines and lines[0].startswith("#"):
        lines.pop(0)
    return list(csv.DictReader(lines))


def _answer(value: str, path: Path, line: int) -> bool:
    answer = value.strip().lower()
    if answer not in {"yes", "no"}:
        raise ValueError(f"{path.name} row {line}: answer yes or no, not {value!r}")
    return answer == "yes"


def rater_copy(sheet: Path, rater: str) -> Path:
    return sheet.with_name(f"{sheet.stem}--{rater}.csv")


def settlement(sheet: Path) -> Path:
    return sheet.with_name(f"{sheet.stem}--settled.csv")


def give_to_raters(sheet: Path) -> list[Path]:
    """One untouched copy of the sheet per labeller; an existing copy is never overwritten."""
    copies = []
    for rater in LABELLERS:
        copy = rater_copy(sheet, rater)
        if not copy.exists():
            rows = read_sheet(sheet)
            write_sheet(copy, (*rows[0], NOTE), [[*row.values(), ""] for row in rows])
            _guided(copy)
        copies.append(copy)
    return copies


def settlement_sheet(sheet: Path) -> Path:
    """Both raters' answers side by side; agreed rows come settled, disagreements blank."""
    rated = {rater: read_sheet(rater_copy(sheet, rater)) for rater in LABELLERS}
    first, second = (rated[rater] for rater in LABELLERS)
    if [[r[k] for k in _KEY] for r in first] != [[r[k] for k in _KEY] for r in second]:
        raise ValueError(f"{sheet.name}: the raters' copies hold different aliases")
    rows = []
    for line, (one, two) in enumerate(zip(first, second, strict=True), 2):
        answers = [_answer(row[ANSWER], sheet, line) for row in (one, two)]
        agreed = ("yes" if answers[0] else "no") if answers[0] == answers[1] else ""
        rows.append(
            [*(one[k] for k in _KEY), one[ANSWER], one[NOTE], two[ANSWER], two[NOTE], agreed]
        )
    path = settlement(sheet)
    if path.exists():
        raise ValueError(f"{path.name} exists; settle it instead of rebuilding it")
    first_rater, second_rater = LABELLERS
    header = (*_KEY, first_rater, f"{first_rater} note", second_rater, f"{second_rater} note")
    write_sheet(path, (*header, SETTLED, NOTE), [[*row, ""] for row in rows])
    _guided(path)
    return path


def settled_precision(sheet: Path) -> DomainPrecision:
    """Precision from the settlement sheet; refused while any row is unsettled."""
    path = settlement(sheet)
    rows = read_sheet(path)
    return alias_precision(
        [(row["kind"], _answer(row[SETTLED], path, line)) for line, row in enumerate(rows, 2)]
    )
