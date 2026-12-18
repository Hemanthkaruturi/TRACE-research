"""Reference text extractor: one list of text units per file.

Used by validate.py and by the BM25 smoke test. Your own parser can differ;
the scorer only needs your returned text to contain the gold anchor.
"""
import csv, json, os, re
from email import policy
from email.parser import BytesParser


def norm(s):
    s = s.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def units(fp):
    ext = os.path.splitext(fp)[1].lower()
    out = []
    if ext == ".docx":
        from docx import Document
        d = Document(fp)
        out += [p.text for p in d.paragraphs if p.text.strip()]
        for t in d.tables:
            for r in t.rows:
                out.append(" | ".join(c.text for c in r.cells))
    elif ext == ".pptx":
        from pptx import Presentation
        for i, s in enumerate(Presentation(fp).slides, 1):
            for sh in s.shapes:
                if sh.has_text_frame:
                    out += [p.text for p in sh.text_frame.paragraphs if p.text.strip()]
                if sh.has_table:
                    for r in sh.table.rows:
                        out.append(" | ".join(c.text for c in r.cells))
            if s.has_notes_slide:
                out.append(s.notes_slide.notes_text_frame.text)
    elif ext == ".xlsx":
        from openpyxl import load_workbook
        for ws in load_workbook(fp, read_only=True).worksheets:
            for r in ws.iter_rows(values_only=True):
                out.append(" | ".join("" if v is None else str(v) for v in r))
    elif ext == ".pdf":
        from pypdf import PdfReader
        # one unit per page: PDF tables come out one cell per line, so lines are joined in reading order
        for p in PdfReader(fp).pages:
            out.append(re.sub(r"\s*\n\s*", " ", p.extract_text() or ""))
    elif ext == ".csv":
        with open(fp, newline="") as f:
            out = [",".join(r) for r in csv.reader(f)]
    elif ext == ".json":
        data = json.load(open(fp))
        out = [f"{m['ts']} {m['user']}: {m['text']}" for m in data["messages"]]
    elif ext == ".eml":
        msg = BytesParser(policy=policy.default).parse(open(fp, "rb"))
        body = msg.get_body(preferencelist=("plain",)).get_content()
        out = [f"Subject: {msg['subject']} Date: {msg['date']} From: {msg['from']}"]
        out += [b for b in re.split(r"\n\s*\n|\n(?=- |> )", body) if b.strip()]
    else:
        out = [b for b in re.split(r"\n\s*\n|\n(?=- )", open(fp, encoding="utf-8").read()) if b.strip()]
    return [u.strip() for u in out if u.strip()]
