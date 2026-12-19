"""Opus grading for the cross-domain stage (spec 005 FR-6, FR-7): persona blind questions,
pooled evidence judged one session per question, and paraphrase reviews, each with the share
H1 checks by hand. Sessions come from connectors.llm.claude_code; this module only builds
their inputs from what each task may see and reads their answers."""

import csv
import hashlib
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from config.confirmation import (
    JUDGE_SPOT_CHECKS,
    LABELS,
    PERSONAS,
    POOL_DEPTH,
    SEED,
    SPOT_AGREEMENT,
    SPOT_CHECKS,
    TITLE_SAMPLE,
)
from connectors.corpus.sheets import write_sheet
from connectors.llm.claude_code import Session, json_answer
from core.retrieval.corpus import Document, Unit, stable_order
from core.retrieval.domain_scoring import DomainQuestion, Gold

Grader = Callable[[str, str], Session]
_PERSONA_BRIEFS = {
    "newcomer": "someone new to this field who needs to find their way in it",
    "expert": "an experienced specialist in this field doing their everyday work",
    "manager": "a manager who must make a decision and needs facts from these documents",
}


@dataclass(frozen=True)
class Candidate:
    document: str
    title: str
    start: int
    end: int
    text: str

    @property
    def key(self) -> str:
        return f"{self.document}:{self.start}:{self.end}"


def _seeded(items: Iterable[str], salt: str) -> list[str]:
    return sorted(items, key=lambda item: stable_order(SEED, f"{salt}:{item}"))


def title_sample(documents: Mapping[str, Document]) -> list[str]:
    """Up to TITLE_SAMPLE distinct titles (or company names), seeded; never document text."""
    titles = {doc.title.strip() for doc in documents.values() if doc.title.strip()}
    return sorted(_seeded(titles, "titles")[:TITLE_SAMPLE])


def persona_split(total: int) -> list[int]:
    """A domain's question count split across the personas, the first taking any extra."""
    return [total // len(PERSONAS) + (i < total % len(PERSONAS)) for i in range(len(PERSONAS))]


def persona_prompt(persona: str, description: str, titles: Sequence[str], count: int) -> str:
    return "\n".join(
        [
            f"You are {_PERSONA_BRIEFS[persona]}. You have a collection of documents you have "
            "not read. All you know about it is this description and a list of its titles.",
            "",
            f"Description: {description}",
            "",
            "Titles:",
            *(f"- {title}" for title in titles),
            "",
            f"Write {count} questions you would really search this collection "
            "for in your work, each with the task that leads to it. Write them in your own "
            "words, as you would ask them on an ordinary day; do not guess at what the "
            "documents say.",
            'Reply with only a JSON array of {"task": "...", "question": "..."} objects.',
        ]
    )


def write_questions(
    domain: str,
    description: str,
    titles: Sequence[str],
    total: int,
    grader: Grader,
    out: Path,
) -> Path:
    """Three persona sessions, then the questions frozen with their hash; never rewritten."""
    if out.exists():
        return out
    lines = []
    for persona, count in zip(PERSONAS, persona_split(total), strict=True):
        prompt = persona_prompt(persona, description, titles, count)
        session = grader(prompt, f"questions-{domain}-{persona}")
        answers = json_answer(session.text)
        if not isinstance(answers, list) or len(answers) != count:
            raise ValueError(f"{domain} {persona}: expected {count} questions")
        for number, answer in enumerate(answers, 1):
            question, task = str(answer["question"]).strip(), str(answer["task"]).strip()
            if not question:
                raise ValueError(f"{domain} {persona} question {number} is empty")
            lines.append(
                {
                    "id": f"blind-{domain}-{persona}-{number:02d}",
                    "persona": persona,
                    "task": task,
                    "text": question,
                    "session": session.record.name,
                }
            )
    body = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(body)
    out.with_suffix(".sha256").write_text(hashlib.sha256(body.encode()).hexdigest() + "\n")
    return out


def pool(
    question: DomainQuestion,
    systems: Iterable[Sequence[Unit]],
    bm25: Sequence[Unit],
    qwen: Sequence[Unit],
    documents: Mapping[str, Document],
) -> list[Candidate]:
    """Every system's in-budget units plus BM25's and Qwen's top 20, deduplicated and shuffled
    by a seeded hash, so neither order nor content says which system found a candidate."""
    seen: dict[str, Candidate] = {}
    for unit in [*(u for units in systems for u in units), *bm25[:POOL_DEPTH], *qwen[:POOL_DEPTH]]:
        doc = documents[unit.source_id]
        found = Candidate(doc.id, doc.title, unit.start, unit.end, doc.text[unit.start : unit.end])
        seen.setdefault(found.key, found)
    return [seen[key] for key in _seeded(seen, f"pool:{question.id}")]


def judge_prompt(question: str, candidates: Sequence[Candidate]) -> str:
    lines = [
        "Below is a question and passages from a document collection. Label each passage "
        '"relevant" if it states something the answer needs, "partly relevant" if it is on '
        'the topic but does not give what the answer needs, or "not relevant". Judge each '
        "passage on its own text.",
        "",
        f"Question: {question}",
        "",
    ]
    for number, c in enumerate(candidates, 1):
        lines += [
            f"[{number}] Title: {c.title or '(none)'} | Location: {c.document}, "
            f"characters {c.start}-{c.end}",
            c.text,
            "",
        ]
    lines.append(
        'Reply with only a JSON array with one {"passage": <number>, "label": "relevant", '
        '"partly relevant" or "not relevant", "reason": "<short reason>"} object per passage, '
        "in order."
    )
    return "\n".join(lines)


def _yes_no(value: object, where: str) -> bool:
    answer = str(value).strip().lower()
    if answer not in {"yes", "no"}:
        raise ValueError(f"{where}: answer yes or no, not {value!r}")
    return answer == "yes"


def judge(
    question: DomainQuestion, candidates: Sequence[Candidate], grader: Grader
) -> dict[str, dict[str, str]]:
    """One session labels all of a question's candidates: label and reason per candidate."""
    session = grader(judge_prompt(question.text, candidates), f"judge-{question.id}")
    answers = json_answer(session.text)
    if not isinstance(answers, list) or [a.get("passage") for a in answers] != list(
        range(1, len(candidates) + 1)
    ):
        raise ValueError(f"{question.id}: Opus did not judge every passage once, in order")
    labelled = {}
    for n, (c, a) in enumerate(zip(candidates, answers, strict=True), 1):
        label = str(a.get("label", "")).strip().lower()
        if label not in LABELS:
            raise ValueError(f"{question.id} passage {n}: label {label!r}")
        labelled[c.key] = {"label": label, "reason": str(a.get("reason", ""))}
    return labelled


def judge_check_sheet(
    path: Path,
    questions: Mapping[str, str],
    candidates: Mapping[str, Sequence[Candidate]],
) -> None:
    """H1's 20 judged candidates for a domain, seeded, blank, and never Opus's answers."""
    every = {f"{qid}|{c.key}": (qid, c) for qid, found in candidates.items() for c in found}
    picked = sorted(_seeded(every, "h1-judge")[:JUDGE_SPOT_CHECKS])
    rows = []
    for item in picked:
        qid, c = every[item]
        rows.append([qid, questions[qid], c.key, c.title, c.text, "", ""])
    header = (
        "question_id",
        "question",
        "candidate",
        "title",
        "text",
        "evidence (yes or no)",
        "note",
    )
    write_sheet(path, header, rows)


def checked_labels(path: Path) -> dict[tuple[str, str], str]:
    found = {}
    for row in _rows(path):
        label = row["label (relevant, partly relevant or not relevant)"].strip().lower()
        if label not in LABELS:
            raise ValueError(f"{path.name}: label {label!r}")
        found[(row["question_id"], row["candidate"])] = label
    return found


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as sheet:
        return list(csv.DictReader(sheet))


def review_prompt(pairs: Sequence[tuple[str, str]]) -> str:
    lines = [
        "Each row gives a search question and a rewording of it. Accept a rewording only if "
        "it asks for exactly the same thing, keeps every name, number and term that "
        "identifies what is asked, and reads as a natural question; otherwise reject it.",
        "",
    ]
    for number, (original, paraphrase) in enumerate(pairs, 1):
        lines += [f"Row {number}", f"  original: {original}", f"  rewording: {paraphrase}"]
    lines += [
        "",
        'Reply with only a JSON array with one {"row": <number>, "decision": "accept" or '
        '"reject", "note": "<short reason, may be empty>"} object per row, in order.',
    ]
    return "\n".join(lines)


_DECISION = "decision (accept or reject)"


def review_with_opus(sheet: Path, grader: Grader, name: str) -> Path:
    """Opus's decisions on a review sheet, written beside it; never re-run once written."""
    out = sheet.with_name(f"{sheet.stem}--opus.csv")
    if out.exists():
        return out
    rows = _rows(sheet)
    session = grader(review_prompt([(r["original"], r["paraphrase"]) for r in rows]), name)
    answers = json_answer(session.text)
    if not isinstance(answers, list) or [a.get("row") for a in answers] != list(
        range(1, len(rows) + 1)
    ):
        raise ValueError(f"{sheet.name}: Opus did not decide every row once, in order")
    for row, answer in zip(rows, answers, strict=True):
        decision = str(answer["decision"]).strip().lower()
        if decision not in {"accept", "reject"}:
            raise ValueError(f"{sheet.name}: decision {decision!r}")
        row |= {_DECISION: decision, "reviewer": "Opus", "note": str(answer.get("note", ""))}
    write_sheet(out, list(rows[0]), [list(row.values()) for row in rows])
    return out


def review_check_sheet(sheet: Path, full: bool = False) -> Path:
    """H1's blank copy: 15 seeded rows, or all when Opus fell short; never overwritten."""
    out = sheet.with_name(f"{sheet.stem}--H1{'-full' if full else ''}.csv")
    if out.exists():
        return out
    rows = _rows(sheet)
    if not full:
        keep = set(_seeded((r["question_id"] for r in rows), "h1-review")[:SPOT_CHECKS])
        rows = [r for r in rows if r["question_id"] in keep]
    write_sheet(out, list(rows[0]), [[*row.values()][:-3] + ["", "H1", ""] for row in rows])
    return out


def reviewed(sheet: Path) -> tuple[Path, str]:
    """The sheet whose decisions stand, and whose: Opus at 14 of 15 agreement, else H1's."""
    opus = {
        r["question_id"]: r[_DECISION] for r in _rows(sheet.with_name(f"{sheet.stem}--opus.csv"))
    }
    check = _rows(review_check_sheet(sheet))
    if any(r[_DECISION].strip().lower() not in {"accept", "reject"} for r in check):
        raise ValueError(f"H1 has not reviewed {sheet.stem}--H1.csv")
    agreed = sum(opus[r["question_id"]] == r[_DECISION].strip().lower() for r in check)
    if agreed >= SPOT_AGREEMENT:
        return sheet.with_name(
            f"{sheet.stem}--opus.csv"
        ), f"Opus (agreement {agreed} of {len(check)})"
    return review_check_sheet(sheet, full=True), f"H1 (Opus agreed on {agreed} of {len(check)})"


def blind_questions(path: Path) -> list[DomainQuestion]:
    """The frozen persona questions, without evidence: the input to the pool phase."""
    lines = [json.loads(line) for line in path.read_text().splitlines()]
    return [DomainQuestion(line["id"], line["text"], ()) for line in lines]


def labelled_questions(path: Path) -> tuple[list[DomainQuestion], list[str]]:
    """Questions with their relevant candidates as evidence, and the IDs of those with none
    in their pool (unanswerable in pool: excluded from scoring, counted)."""
    answerable, unanswerable = [], []
    for line in path.read_text().splitlines():
        found = json.loads(line)
        gold = tuple(
            Gold(c["document"], c["start"], c["end"])
            for c in found["candidates"]
            if c["label"] == "relevant"
        )
        if gold:
            answerable.append(DomainQuestion(found["id"], found["text"], gold))
        else:
            unanswerable.append(found["id"])
    return answerable, unanswerable
