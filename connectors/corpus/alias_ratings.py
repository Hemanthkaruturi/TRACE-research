"""G1 alias ratings (RFC-0006 §7): L1 and L2 each rate a copy of a domain's alias sheet on
their own, then settle their disagreements together on one settlement sheet."""

import csv
import shutil
from pathlib import Path

from config.confirmation import LABELLERS
from connectors.corpus.sheets import write_sheet
from core.retrieval.alias_gate import DomainPrecision, alias_precision

ANSWER = "correct (yes or no)"
SETTLED = "settled (yes or no)"
_KEY = ("alias", "name", "kind", "scope", "document", "context")


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as sheet:
        return list(csv.DictReader(sheet))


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
            shutil.copyfile(sheet, copy)
        copies.append(copy)
    return copies


def settlement_sheet(sheet: Path) -> Path:
    """Both raters' answers side by side; agreed rows come settled, disagreements blank."""
    rated = {rater: _rows(rater_copy(sheet, rater)) for rater in LABELLERS}
    first, second = (rated[rater] for rater in LABELLERS)
    if [[r[k] for k in _KEY] for r in first] != [[r[k] for k in _KEY] for r in second]:
        raise ValueError(f"{sheet.name}: the raters' copies hold different aliases")
    rows = []
    for line, (one, two) in enumerate(zip(first, second, strict=True), 2):
        answers = [_answer(row[ANSWER], sheet, line) for row in (one, two)]
        agreed = ("yes" if answers[0] else "no") if answers[0] == answers[1] else ""
        rows.append([*(one[k] for k in _KEY), one[ANSWER], two[ANSWER], agreed])
    path = settlement(sheet)
    if path.exists():
        raise ValueError(f"{path.name} exists; settle it instead of rebuilding it")
    write_sheet(path, (*_KEY, *LABELLERS, SETTLED), rows)
    return path


def settled_precision(sheet: Path) -> DomainPrecision:
    """Precision from the settlement sheet; refused while any row is unsettled."""
    path = settlement(sheet)
    rows = _rows(path)
    return alias_precision(
        [(row["kind"], _answer(row[SETTLED], path, line)) for line, row in enumerate(rows, 2)]
    )
