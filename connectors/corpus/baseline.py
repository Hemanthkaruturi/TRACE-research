import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from connectors.corpus.releases import documents, rows
from core.retrieval.corpus import Document
from core.retrieval.routing import RoutingCard


@dataclass(frozen=True)
class Baseline:
    """The RFC-0002 reference run whose tiers and cohorts a follow-up run reuses."""

    directory: Path
    commit: str
    exposed: list[str]
    ambiguous: frozenset[str]
    tiers: dict[str, list[str]]


def read_baseline(directory: Path) -> Baseline:
    results = json.loads((directory / "results.json").read_text())
    exposed = json.loads((directory / "splits.json").read_text())["exposed"]
    tiers = json.loads((directory / "tiers.json").read_text())
    if not isinstance(exposed, list) or not all(isinstance(key, str) for key in exposed):
        raise ValueError(f"{directory / 'splits.json'} has no exposed question IDs")
    return Baseline(
        directory,
        str(results["git_commit"]),
        exposed,
        frozenset(results.get("ambiguous_source_ids", ())),
        {label: list(tier["source_ids"]) for label, tier in tiers.items()},
    )


def select_documents(path: Path, ids: Iterable[str]) -> dict[str, Document]:
    """Stream the corpus once and keep only the named documents."""
    wanted = set(ids)
    found = {doc.id: doc for doc in documents(path) if doc.id in wanted}
    missing = wanted - found.keys()
    if missing:
        raise ValueError(
            f"{len(missing)} baseline source IDs are not in the corpus, e.g. {min(missing)}"
        )
    return found


def gold_answers(path: Path) -> dict[str, str]:
    return {
        str(row["question_id"]): str(row["gold_answer"] or "")
        for row in rows(path, ["question_id", "gold_answer"])
    }


def baseline_cards(baseline: Baseline) -> dict[str, RoutingCard]:
    """Routing-card fields recorded by the baseline run, keyed by source ID."""
    cards = {}
    with (baseline.directory / "routing-cards.jsonl").open() as lines:
        for line in lines:
            row = json.loads(line)
            cards[row["source_id"]] = RoutingCard(
                row["source_id"],
                row["version"],
                row["title"],
                tuple(row["fields"]),
                "",
                tuple(row["entities"]),
            )
    return cards
