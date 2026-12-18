import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import cast

import pytest

from config.sources import ProductPackage
from connectors.corpus.product_package import corpus_hash, file_blocks, read_package
from connectors.results.product_report import best_system, product_report
from connectors.search.product_runner import run_mode, standalone
from connectors.search.product_track import ProductModels
from connectors.search.scale_models import GLiNER, ProfileReranker, ScaleEncoder
from core.retrieval.codenames import Codename, CodenameBook, codenames
from core.retrieval.corpus import Document, table_units
from core.retrieval.expansion import acronyms, build_expansion, product_match
from core.retrieval.product_brief import (
    Evidence,
    PackageQuestion,
    QuestionScore,
    Returned,
    compare,
    failure_category,
    false_confidence_threshold,
    folds,
    has_anchor,
    per_metric,
    score_question,
    trap_type,
)
from tests.test_fixes import _Encoder, _Reranker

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
    assert failure_category(item, "Aster 7 memory?", text, units, ranked, 60) == "codename gap"
    assert trap_type("Copy of PRD_Aster7_Family_v1.2.docx") == "duplicate"
    assert trap_type("PRD_Aster7_Family_v1.2.docx") == "Aster 7 lineup PRD"
    # A question naming no product has a vocabulary gap, not a codename gap.
    assert failure_category(item, "memory?", text, units, ranked, 40) == "vocabulary gap"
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


def _pdf_bytes(lines: list[str]) -> bytes:
    """A one-page PDF with one text line per entry."""
    text = " ".join(f"({line}) Tj T*" for line in lines)
    stream = f"BT /F1 12 Tf 14 TL 72 720 Td {text} ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


def _package(root: Path) -> Path:
    from docx import Document as WordDocument
    from openpyxl import Workbook
    from pptx import Presentation
    from pptx.util import Inches

    corpus = root / "pkg" / "corpus"
    corpus.mkdir(parents=True)
    word = WordDocument()
    word.add_paragraph("Aster 7 lineup: Aster 7 Pro Max (codename K3).")
    word.add_paragraph("")
    table = word.add_table(rows=2, cols=4)
    for row, cells in zip(
        table.rows,
        [("Spec", "Aster 7", "Pro", "Pro Max"), ("RAM", "8GB", "12GB", "16GB")],
        strict=True,
    ):
        for cell, value in zip(row.cells, cells, strict=True):
            cell.text = value
    word.save(str(corpus / "prd.docx"))
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[5])
    slide.shapes.title.text = "Launch"  # type: ignore[union-attr]
    grid = slide.shapes.add_table(2, 2, Inches(1), Inches(2), Inches(4), Inches(1)).table
    for r, cells in enumerate([("Spec", "Value"), ("Screen size", "6.7 inch")]):
        for c, value in enumerate(cells):
            grid.cell(r, c).text = value
    slide.notes_slide.notes_text_frame.text = "Speaker: say 6.7"  # type: ignore[union-attr]
    deck.save(str(corpus / "deck.pptx"))
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    for row in (("Claim", "Status"), ("IP68", "approved"), (None, "pending")):
        sheet.append(row)
    book.save(corpus / "claims.xlsx")
    (corpus / "brief.pdf").write_bytes(_pdf_bytes(["Codename Heron", "Charger: no"]))
    (corpus / "sheet.csv").write_text("param,K1,K3\nRAM,8,16\n")
    (corpus / "mail.eml").write_text(
        "Subject: Dates moved\nDate: Mon, 01 Dec 2026 10:00:00 +0000\nFrom: a@example.com\n"
        "Content-Type: text/plain\n\nLaunch moves to March.\n\n> earlier: February\n"
    )
    (corpus / "chat.json").write_text(
        json.dumps(
            {
                "channel": "#kestrel-launch",
                "messages": [
                    {"ts": "10:00", "user": "ravi", "text": "K3 panel 6.78"},
                    {"ts": "10:01", "user": "lena", "text": "lunch?"},
                ],
            }
        )
    )
    (corpus / "notes.md").write_text("# Review\n\n- vendor swap\n- deck still says 6.7\n")
    (root / "pkg" / "eval").mkdir()
    (root / "pkg" / "eval" / "questions.jsonl").write_text(json.dumps(_RAW[0]) + "\n")
    (root / "pkg" / "README.md").write_text("Answers: RAM 8GB")
    return corpus


def _words(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]


def test_blocks_match_the_reference_extractor_and_units_resolve(tmp_path: Path) -> None:
    # E1: every file type reads as the reference extractor does; eval/ and README stay out.
    corpus = _package(tmp_path)
    extractor = _extractor()
    for path in sorted(corpus.iterdir()):
        assert [block.text for block in file_blocks(path)] == extractor.units(str(path)), path
    entry = ProductPackage("fixture", "pkg", corpus_hash(corpus))
    package = read_package(tmp_path, entry)
    assert sorted(doc.id for doc in package.documents) == sorted(p.name for p in corpus.iterdir())
    assert (package.failures, [q.id for q in package.questions]) == ({}, ["Q01"])
    sources = {doc.id: doc for doc in package.documents}
    units = table_units(package.documents, package.blocks, _words)
    assert all(unit.resolves(sources[unit.source_id]) for unit in units)
    assert not any("Answers" in unit.index_text for unit in units)


def test_table_rows_keep_their_header_and_long_text_is_windowed(tmp_path: Path) -> None:
    # E2: a row is one unit indexed with its header; a 600-word paragraph is cut at 256.
    corpus = _package(tmp_path)
    (corpus / "long.md").write_text(" ".join(f"w{n}" for n in range(600)))
    package = read_package(tmp_path, ProductPackage("fixture", "pkg", corpus_hash(corpus)))
    units = table_units(package.documents, package.blocks, _words)
    row = next(u for u in units if u.evidence == "RAM | 8GB | 12GB | 16GB")
    assert row.index_text == "prd.docx\nSpec | Aster 7 | Pro | Pro Max\nRAM | 8GB | 12GB | 16GB"
    assert has_anchor("RAM | 8GB | 12GB | 16GB", row.evidence)
    assert [u.tokens for u in units if u.source_id == "long.md"] == [256, 256, 88]
    assert any(u.evidence.startswith("Aster 7 lineup") for u in units)
    # A chat message is a unit of its own, with its timestamp, author and channel.
    chat = [u for u in units if u.source_id == "chat.json"]
    assert [u.evidence for u in chat] == ["10:00 ravi: K3 panel 6.78", "10:01 lena: lunch?"]
    assert chat[0].index_text == "chat.json\n#kestrel-launch\n10:00 ravi: K3 panel 6.78"


def test_broken_files_are_counted_and_a_changed_package_is_refused(tmp_path: Path) -> None:
    # E3: one corrupt xlsx is a failure for its type; a hash mismatch stops before indexing.
    corpus = _package(tmp_path)
    (corpus / "broken.xlsx").write_bytes(b"not a zip")
    package = read_package(tmp_path, ProductPackage("fixture", "pkg", corpus_hash(corpus)))
    assert (package.failures, package.failed_files) == ({"xlsx": 1}, ["broken.xlsx"])
    assert len(package.documents) == 8
    with pytest.raises(ValueError, match="does not match"):
        read_package(tmp_path, ProductPackage("fixture", "pkg", "0" * 64))


def _extractor() -> ModuleType:
    spec = importlib.util.spec_from_file_location("v2_extract", _SCORER.parent / "extract.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Fields:
    def extract(self, text: str) -> list[object]:
        return []


def _track_questions() -> list[dict[str, object]]:
    def ask(qid: str, anchor: str, file: str, answerable: bool = True) -> dict[str, object]:
        evidence = [
            {"files": [file], "anchor": anchor, "value": "", "variant": "", "status": "current"}
        ]
        raw = _question(qid, "spec", evidence if answerable else [], ("deck.pptx",), answerable)
        raw["question"] = f"What is the {anchor}?"
        raw["question_paraphrase"] = f"Tell me about {anchor.lower()}"
        return raw

    return [
        ask("Q01", "RAM | 8GB | 12GB | 16GB", "prd.docx"),
        ask("Q02", "Screen size", "deck.pptx"),
        ask("Q03", "IP68", "claims.xlsx"),
        ask("Q04", "vendor swap", "notes.md"),
        ask("Q05", "unknown", "", answerable=False),
    ]


def test_track_runs_every_system_and_reports_in_template_order(tmp_path: Path) -> None:
    # E8: S1-S9, S3 + product match, selective S7 and controls on both wordings; failures
    # are cells; template order.
    corpus = _package(tmp_path)
    questions = tmp_path / "pkg" / "eval" / "questions.jsonl"
    questions.write_text("".join(json.dumps(q) + "\n" for q in _track_questions()))
    package = read_package(tmp_path, ProductPackage("fixture", "pkg", corpus_hash(corpus)))
    fields = cast("GLiNER", _Fields())
    mode = standalone(package, _words, fields)
    models = ProductModels(
        cast("ScaleEncoder", _Encoder()),
        cast("ScaleEncoder", _Encoder()),
        cast("ProfileReranker", _Reranker()),
        fields,
    )
    payload: dict[str, object] = {
        "git_commit": "abc",
        "seed": 1,
        "hardware": "test",
        "licenses": [],
        "package": {
            "name": "fixture",
            "folder": "pkg",
            "corpus_sha256": "0" * 64,
            "kind": "internal generated dataset",
            "parser_failures": {},
        },
    }
    run_mode(tmp_path / "out", package, mode, models, _words, payload, lambda _status: None)
    cells = cast("list[dict[str, object]]", payload["cells"])
    failed = cast("list[dict[str, str]]", payload["failed_cells"])
    names = {str(c["system"]) for c in cells} | {c["system"] for c in failed}
    assert len(names) == 14
    for prefix in ("S7 hybrid, Qwen3", "S8 ", "S9a ", "control: S9b", "S3 + product match"):
        assert any(name.startswith(prefix) for name in names), prefix
    assert {c["wording"] for c in cells} == {"question", "question_paraphrase"}
    assert all(c["failed"].startswith("ValueError") for c in failed)
    runs = sorted((tmp_path / "out" / "runs").iterdir())
    assert len(runs) == 2 * len({str(c["system"]) for c in cells})
    s1 = runs[[p.name for p in runs].index("s1-bm25-standalone-question.jsonl")]
    scored = subprocess.run(  # noqa: S603 - fixed argv: this interpreter and the package scorer
        [sys.executable, "-I", str(_SCORER), str(questions), str(s1), "--budget", "8000"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "ALL" in scored
    audit = cast("dict[str, int]", cells[0]["audit"])
    assert audit["invalid_citations"] == 0 and audit["unique_unit_citations_checked"] > 0
    cast("dict[str, object]", payload["package"])["questions_sha256"] = "ab" * 32
    report = product_report(payload)
    assert "SHA-256 `abababababababab…`" in report
    assert "false confidence is not a decision metric" in report
    headings = [line for line in report.splitlines() if line.startswith("## ")]
    assert [h.split(".")[0] for h in headings] == [f"## {n}" for n in range(1, 10)]
    # E12: the chat export has its own slice table, and section 9 is written from the data.
    assert "### Chat export" in report
    assert "- **Paraphrase wording:**" in report.split("## 9.")[1]
    assert "Unit lengths (tokens) per source" in report and "| table-aware | docx |" in report


def test_runs_record_the_question_file_hash(tmp_path: Path) -> None:
    # E11: the questions file's hash is recorded, changes with the file and reaches the report.
    corpus = _package(tmp_path)
    entry = ProductPackage("fixture", "pkg", corpus_hash(corpus))
    first = read_package(tmp_path, entry).questions_sha256
    path = tmp_path / "pkg" / "eval" / "questions.jsonl"
    path.write_text(path.read_text().replace("original Q01", "original Q01?"))
    second = read_package(tmp_path, entry).questions_sha256
    assert len(first) == 64 and first != second


def test_best_system_considers_every_tested_system_but_not_s1_or_controls() -> None:
    # E12: S7 leads paraphrased current recall; a control and S1 score higher but don't count.
    def row(system: str, value: float, wording: str = "question_paraphrase") -> dict[str, object]:
        return {
            "system": system,
            "wording": wording,
            "metrics": {"current_recall": {"interval": {"value": value}}},
        }

    rows = [
        row("S1 BM25", 0.99),
        row("S5 routing cards", 0.75),
        row("S7 hybrid, Qwen3-0.6B", 0.78),
        row("control: S6, hand-written dictionary (upper bound)", 0.95),
        row("S8 S6 + S7", 0.99, "question"),
    ]
    assert best_system(rows) == "S7 hybrid, Qwen3-0.6B"


def test_expansion_comes_from_the_files_and_the_generic_list(tmp_path: Path) -> None:
    # E13: acronyms come from the files' own definitions; an acronym with two long forms is
    # dropped; roles such as "Priya (PM)" fail the initials check; model shorthand is derived.
    texts = [
        "The phone enters engineering validation (EVT) next week.",
        "Owner: Priya (PM).",
        "Appendix C. GA: general availability. EOS: end of sale. SKU: stock-keeping unit.",
        "- Aster 6 EOS: retail wants it on shelves until June",
        "CAP (camera app) and the camera access policy (CAP) disagree.",
    ]
    found = acronyms(texts)
    assert found == {
        "EVT": "engineering validation",
        "GA": "general availability",
        "EOS": "end of sale",
        "SKU": "stock-keeping unit",
    }
    book = CodenameBook(
        {
            "K3": Codename("K3", "Aster 7 Pro Max", ("prd.docx",)),
            "K2": Codename("K2", "Aster 7 Pro", ("prd.docx",)),
            "Heron": Codename("Heron", "Aster 6", ("brief.pdf",)),
        },
        (),
    )
    question = "What is the display size of the Aster 7 Pro Max at EOS?"
    ingest = build_expansion(texts, book, ()).expand(question)
    assert "end of sale" in ingest and "A7 Pro Max" in ingest and "screen" not in ingest
    expanded = build_expansion(texts, book, [("display", "screen", "panel")]).expand(question)
    for term in ("K3", "A7 Pro Max", "screen", "panel", "end of sale"):
        assert term in expanded, term
    assert not re.search(r"A7 Pro(?! Max)", expanded) and " K2" not in expanded
    matcher = product_match(book)
    question = "What is the display size of the Aster 7 Pro Max?"
    assert matcher.score(question, "K3 panel 6.78") == 1.0
    assert matcher.score(question, "Aster6_Product_Brief.pdf display 6.7") == -1.0
    assert matcher.score(question, "Aster 7 Pro: 6.3 inch") == -1.0
    assert matcher.score(question, "parental leave policy") == 0.0
