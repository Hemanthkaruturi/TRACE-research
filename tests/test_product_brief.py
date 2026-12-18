import json
import subprocess
import sys
from pathlib import Path

import pytest

from core.retrieval.codenames import codenames
from core.retrieval.corpus import Document
from core.retrieval.product_brief import (
    Evidence,
    PackageQuestion,
    QuestionScore,
    Returned,
    compare,
    failure_category,
    false_confidence_threshold,
    folds,
    per_metric,
    score_question,
)

_SCORER = Path(__file__).parents[1] / "aster7_v2" / "eval" / "score.py"


def _question(
    qid: str,
    category: str,
    evidence: list[dict[str, object]],
    must_not: tuple[str, ...] = (),
    answerable: bool = True,
) -> dict[str, object]:
    return {
        "qid": qid,
        "category": category,
        "question": f"original {qid}",
        "question_paraphrase": f"paraphrase {qid}",
        "answerable": answerable,
        "evidence": evidence,
        "must_not": list(must_not),
    }


_RAW = [
    _question(
        "Q01",
        "spec_conflict",
        [
            {
                "files": ["prd.docx"],
                "anchor": "Display (diagonal)",
                "value": "6.8",
                "variant": "",
                "status": "current",
                "canon": "6.8",
            },
            {
                "files": ["deck.pptx"],
                "anchor": "Screen size",
                "value": "6.7",
                "variant": "",
                "status": "stale",
                "canon": "6.7",
            },
        ],
        ("aster6.pdf",),
    ),
    _question(
        "Q02",
        "spec",
        [
            {
                "files": ["sheet.csv"],
                "anchor": "RAM | 8GB | 12GB",
                "value": "8",
                "variant": "",
                "status": "current",
            }
        ],
        ("aster6.pdf",),
    ),
    _question("Q03", "negative", [], answerable=False),
]
_RUN = {
    "Q01": [
        ("prd.docx", "Display (diagonal) | 6.8-inch", 3.0),
        ("filler.md", "x" * 400, 2.0),
        ("deck.pptx", "Screen size: 6.7 inch", 1.0),
    ],
    "Q02": [("sheet.csv", "RAM,8GB,12GB,16GB", 2.0), ("aster6.pdf", "RAM 8GB", 1.0)],
    "Q03": [("filler.md", "nothing", 0.5)],
}


def _parse(raw: dict[str, object]) -> PackageQuestion:
    items = raw["evidence"]
    assert isinstance(items, list)
    return PackageQuestion(
        str(raw["qid"]),
        str(raw["category"]),
        str(raw["question"]),
        str(raw["question_paraphrase"]),
        bool(raw["answerable"]),
        tuple(
            Evidence(frozenset(e["files"]), e["anchor"], e["value"], e["status"], e.get("canon"))
            for e in items
        ),
        frozenset(raw["must_not"]),  # type: ignore[arg-type]
    )


def _returned(qid: str, chars_per_token: float) -> list[Returned]:
    return [Returned(f, t, s, len(t) / chars_per_token) for f, t, s in _RUN[qid]]


def _reference(tmp_path: Path, budget: int) -> list[float]:
    questions, run = tmp_path / "q.jsonl", tmp_path / "run.jsonl"
    questions.write_text("".join(json.dumps(q) + "\n" for q in _RAW))
    run.write_text(
        "".join(
            json.dumps({"qid": qid, "results": [{"file": f, "text": t} for f, t, _ in rows]}) + "\n"
            for qid, rows in _RUN.items()
        )
    )
    out = subprocess.run(  # noqa: S603 - fixed argv: this interpreter and the package scorer
        [sys.executable, "-I", str(_SCORER), str(questions), str(run), "--budget", str(budget)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    row = next(line for line in out.splitlines() if line.startswith("ALL"))
    return [float(value) for value in row.split()[1:6]]


@pytest.mark.parametrize("budget", [60, 200])
def test_scorer_matches_the_package_scorer(tmp_path: Path, budget: int) -> None:
    # E4: with four characters per token, every metric equals eval/score.py's.
    questions = [_parse(raw) for raw in _RAW]
    scores = {q.id: score_question(q, _returned(q.id, 4), budget) for q in questions}
    table = per_metric(scores)
    names = [
        "evidence_recall",
        "current_recall",
        "conflict_coverage",
        "all_values",
        "contamination",
    ]
    ours = [sum(table[m].values()) / len(table[m]) for m in names]
    assert ours == pytest.approx(_reference(tmp_path, budget), abs=5e-4)


def test_budget_counts_measured_tokens_and_contamination_needs_the_budget() -> None:
    # E4: the cut-off follows the measured token count, not the characters.
    q01, q02 = (_parse(raw) for raw in _RAW[:2])
    by_chars = score_question(q01, _returned("Q01", 4), 60)
    by_tokens = score_question(q01, _returned("Q01", 40), 60)
    assert by_chars.metrics["evidence_recall"] == 0.5
    assert by_tokens.metrics["evidence_recall"] == 1.0
    assert score_question(q02, _returned("Q02", 1), 200).metrics["contamination"] == 1.0
    assert score_question(q02, _returned("Q02", 1), 10).metrics["contamination"] == 0.0


def test_folds_keep_each_question_and_its_wordings_on_one_side() -> None:
    # E5: odd and even folds; a question never sits on both sides.
    questions = [
        PackageQuestion(f"Q{n:02d}", "spec", f"q{n}", f"p{n}", True, (), frozenset())
        for n in range(1, 11)
    ]
    odd, even = folds(questions)
    assert [q.id for q in odd] == ["Q01", "Q03", "Q05", "Q07", "Q09"]
    assert not {q.id for q in odd} & {q.id for q in even}
    assert all(q.wording("question_paraphrase") == f"p{q.number}" for q in even)


def test_threshold_false_confidence_and_comparisons() -> None:
    # E6: 10th percentile threshold; intervals, paired difference and counts against S1.
    threshold = false_confidence_threshold([float(n) for n in range(1, 11)])
    assert threshold == pytest.approx(1.9)
    assert 2.0 > threshold > 1.5 > 0.5
    with pytest.raises(ValueError, match="no answerable"):
        false_confidence_threshold([])
    s1 = {"Q01": 0.0, "Q02": 1.0, "Q03": 0.5}
    s2 = {"Q01": 1.0, "Q02": 1.0, "Q03": 0.0}
    result = compare(s2, s1, "current_recall", 7)
    assert (result["improved"], result["worse"]) == (1, 1)
    assert result["versus_bm25"]["value"] == pytest.approx(0.5 / 3)  # type: ignore[index]
    assert compare(s2, s1, "contamination", 7)["improved"] == 1
    assert per_metric({"Q01": QuestionScore({"evidence_recall": 1.0}, (True,), 2.0)}) == {
        "evidence_recall": {"Q01": 1.0}
    }


def test_missed_items_get_the_first_failure_rule_that_holds() -> None:
    item = Evidence(frozenset({"prd.docx"}), "RAM | 8GB", "8", "current", None)
    ranked = [Returned("other.md", "x", 1.0, 100.0), Returned("prd.docx", "RAM | 8GB", 0.5, 10.0)]
    text = {"prd.docx": "RAM | 8GB | 12GB"}
    assert failure_category(item, "q", {"prd.docx": "RAM"}, {}, ranked, 60) == "parsing"
    assert failure_category(item, "q", text, {"prd.docx": ["RAM"]}, ranked, 60) == "unitization"
    units = {"prd.docx": ["K1 RAM | 8GB"]}
    assert failure_category(item, "memory?", text, units, ranked, 60) == "codename gap"
    units = {"prd.docx": ["RAM | 8GB"]}
    assert failure_category(item, "memory?", text, units, ranked, 60) == "budget crowding"
    assert failure_category(item, "memory?", text, units, ranked, 40) == "vocabulary gap"


def test_codename_dictionary_and_expansion() -> None:
    # E7: statements, a group, variants of a family, a table, and an unparsed mention.
    docs = [
        Document(
            "prd.docx",
            "PRD",
            "docx",
            "The lineup has three models: Aster 7 (codename K1), Aster 7 Pro (codename K2) and "
            "Aster 7 Pro Max (codename K3). Together they are Project Kestrel.",
        ),
        Document(
            "draft.docx",
            "Draft",
            "docx",
            "Kestrel is the 2027 phone family. Working codenames: K1 (base), K0 (Lite).",
        ),
        Document(
            "roadmap.xlsx",
            "Roadmap",
            "xlsx",
            "Row | Product | Codename\n\nRM-1 | Aster 6 / Aster 6 Pro | Heron",
        ),
        Document("notes.md", "Notes", "md", "Is there a codename K9? Nobody knows."),
    ]
    book = codenames(docs)
    assert {code: item.product for code, item in book.names.items()} == {
        "K1": "Aster 7",
        "K2": "Aster 7 Pro",
        "K3": "Aster 7 Pro Max",
        "Kestrel": "Aster 7",
        "K0": "Aster 7 Lite",
        "Heron": "Aster 6",
    }
    assert book.names["K1"].files == ("prd.docx", "draft.docx")
    assert book.unparsed == (("notes.md", "Is there a codename K9?"),)
    assert book.expand("Pro Max display size") == "Pro Max display size"
    assert book.expand("Aster 7 Pro Max display") == "Aster 7 Pro Max display K3"
    assert book.expand("K3 panel") == "K3 panel Aster 7 Pro Max"
