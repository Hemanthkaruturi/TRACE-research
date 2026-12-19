"""Paraphrases for SciFact and LegalBench-RAG (spec 005 FR-6): the existing open-weight rewrite
and check pipeline over the seeded 40-question sample, then the review sheet Opus reviews."""

import json
from pathlib import Path

from config.teachers import openrouter_key
from connectors.corpus.domain_sources import Domain
from connectors.corpus.sheets import paraphrase_sample, review_sheet
from connectors.llm.paraphrase_run import ParaphraseItem, paraphrase
from core.retrieval.domain_scoring import Gold
from core.retrieval.overlap import shared_words

# How much of each piece of evidence the checker sees as the answer the rewrite must keep.
_ANSWER_CHARS = 1500


def _evidence(domain: Domain, gold: Gold) -> str:
    doc = next(d for d in domain.documents if d.id == gold.document)
    if gold.start is None or gold.end is None:
        return f"{doc.title}\n{doc.text}"
    return doc.text[gold.start : gold.end]


def generate(domain: Domain, folder: Path, seed: int) -> Path:
    """Rewrite and check the sample; the review sheet lists the rewrites the checker passed.
    Never re-run once the sheet exists."""
    sheet = folder / "review.csv"
    if sheet.exists():
        return sheet
    folder.mkdir(parents=True, exist_ok=True)
    sample = paraphrase_sample(domain.questions)
    items = []
    for question in sample:
        texts = [_evidence(domain, gold) for gold in question.gold]
        answer = "\n".join(text[:_ANSWER_CHARS] for text in texts)
        items.append(
            ParaphraseItem(question.id, question.text, shared_words(question.text, texts), answer)
        )
    rows: dict[str, dict[str, object]] = {}
    with (folder / "paraphrases.jsonl").open("w") as out:

        def write(row: dict[str, object]) -> None:
            rows[str(row["id"])] = row
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()

        summary = paraphrase(items, openrouter_key(), write, seed)
    (folder / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    passed = [q for q in sample if rows.get(q.id, {}).get("verdict") == "same"]
    review_sheet(sheet, [(q, str(rows[q.id]["rewrite"])) for q in passed])
    return sheet
