"""Sheets (spec 005 FR-6, G1): the paraphrase review and the alias precision sample."""

import csv
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from config.confirmation import ALIAS_SAMPLE, PARAPHRASE_SAMPLE, SEED
from core.retrieval.aliases import AliasGraph
from core.retrieval.corpus import Document, stable_order
from core.retrieval.domain_scoring import DomainQuestion


def write_sheet(path: Path, header: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as sheet:
        writer = csv.writer(sheet)
        writer.writerow(header)
        writer.writerows(rows)


def paraphrase_sample(questions: Sequence[DomainQuestion]) -> list[DomainQuestion]:
    """The seeded 40 questions whose paraphrases are generated and reviewed."""
    ordered = sorted(questions, key=lambda question: stable_order(SEED, f"para:{question.id}"))
    return ordered[:PARAPHRASE_SAMPLE]


def review_sheet(path: Path, pairs: Sequence[tuple[DomainQuestion, str]]) -> None:
    write_sheet(
        path,
        (
            "question_id",
            "original",
            "paraphrase",
            "decision (accept or reject)",
            "reviewer",
            "note",
        ),
        ((q.id, q.text, paraphrase, "", "", "") for q, paraphrase in pairs),
    )


def accepted(path: Path) -> set[str]:
    """Question IDs whose paraphrase a reviewer accepted; only these count (FR-6, eval E10)."""
    with path.open(newline="") as sheet:
        return {
            row["question_id"]
            for row in csv.DictReader(sheet)
            if row["decision (accept or reject)"].strip().lower() == "accept"
        }


def alias_sheet(
    path: Path, graph: AliasGraph, documents: Mapping[str, Document], seed: int = SEED
) -> None:
    """50 aliases sampled with the seed, each with the text that states it, for the G1
    precision check."""
    ordered = sorted(
        graph.aliases,
        key=lambda item: stable_order(seed, f"{item.document}:{item.start}:{item.alias}"),
    )
    rows = []
    for item in ordered[:ALIAS_SAMPLE]:
        text = documents[item.document].text
        context = text[max(0, item.start - 120) : item.end + 120].replace("\n", " ")
        rows.append((item.alias, item.name, item.kind, item.scope, item.document, context, ""))
    write_sheet(
        path, ("alias", "name", "kind", "scope", "document", "context", "correct (yes or no)"), rows
    )
