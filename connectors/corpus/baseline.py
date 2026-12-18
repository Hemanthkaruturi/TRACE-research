import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from tokenizers import Tokenizer

from connectors.corpus.releases import documents, rows
from core.retrieval.corpus import Document, Question, Unit, unitize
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


@dataclass(frozen=True)
class QuestionSets:
    exposed: list[Question]
    original: list[Question]
    paraphrased: list[Question]
    thirds: dict[str, dict[str, str]]


def read_paraphrases(
    path: Path, holdout: Sequence[Question]
) -> tuple[list[Question], dict[str, object]]:
    """Holdout questions with the rewrites the checker passed; the rest are counted, not scored."""
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    by_id = {row["id"]: row for row in rows}
    kept = [
        Question(q.id, by_id[q.id]["rewrite"], q.category, q.gold)
        for q in holdout
        if by_id.get(q.id, {}).get("verdict") == "same"
    ]
    verdicts: dict[str, int] = {}
    for row in rows:
        verdicts[row["verdict"]] = verdicts.get(row["verdict"], 0) + 1
    missing = sorted({q.id for q in holdout} - by_id.keys())
    return kept, {"verdicts": verdicts, "scored": len(kept), "not_rewritten": missing}


def tier_units(
    baseline: Baseline, document_path: Path, tokenizer: Path, tier: str
) -> tuple[list[Document], list[Unit]]:
    """A baseline tier's documents and 256-token units, split exactly as in the baseline run."""
    raw = Tokenizer.from_file(str(tokenizer))
    raw.no_padding()
    raw.no_truncation()
    selected = select_documents(document_path, baseline.tiers[tier])
    docs = [selected[key] for key in baseline.tiers[tier]]
    return docs, unitize(docs, lambda text: raw.encode(text, add_special_tokens=False).offsets)
