---
id: 004-product-brief-retrieval
spec: spec.md
spec_version: 5ce9284451cf4fe9deb3c9450f53dfb17939f3f8cb65a18b31443c844007fdc9
status: not-run
created: 2026-12-18
---

# Evaluations: Product-brief retrieval track on the Aster 7 package

| ID | Scenario | Input | Expected | Covers | How checked |
| --- | --- | --- | --- | --- | --- |
| E1 | Reading every file type | Fixture docx, pptx with notes and a table, xlsx, pdf, csv, eml, Slack json and md, plus an `eval/` folder and README | Block texts equal the reference extractor's units for each file; no unit comes from `eval/` or the README; every unit resolves to its document's file, span and hash | AC-1 | `tests/test_product_brief.py` |
| E2 | Table rows keep label and headers; chat messages stay apart | A docx table with header "Spec, Aster 7, Pro, Pro Max" and a row "RAM, 8GB, 12GB, 16GB"; a 600-token paragraph; a two-message chat export | Each chat message is its own unit with timestamp, author and channel. The row is one unit whose index text holds the header row and the row; the anchor `RAM \| 8GB \| 12GB \| 16GB` matches its evidence; the paragraph is cut into 256-token windows | AC-1 | `tests/test_product_brief.py` |
| E3 | Parser failure and hash | A corrupt xlsx among good files; a package whose files differ from the registered hash | The xlsx is counted as one failure for xlsx and the other files keep their units; the changed package is refused before indexing | AC-1, AC-7, spec §7 | `tests/test_product_brief.py` |
| E4 | Scorer parity, token budget and failure rules | A fixed run file over three fixture questions (a conflict, a single fact, a negative) | With a four-characters-per-token count the metrics equal `eval/score.py`'s; with real tokens the cut-off moves by token count; contamination is 1 for a question returning a `must_not` file within budget and 0 when it lies past the budget; a missed item gets the first plan §1 failure rule that holds | AC-3 | `tests/test_product_brief.py` |
| E5 | Cross-fitting without leakage | 10 questions Q01–Q10 with both wordings | Odd and even folds, each holding both wordings of its questions; a ranker's training set never contains a scored question; changing a scored question's labels leaves its own fitted model unchanged | AC-4 | `tests/test_product_brief.py` |
| E6 | Threshold, intervals and counts | Tuning-fold top-1 scores 1..10 and a negative question scoring 1.5 and 0.5 | Threshold is the 10th percentile; 1.5 is a false-confidence case and 0.5 is not; each metric has a 95% interval, a paired difference against S1 and improved/worse counts | AC-3, AC-4 | `tests/test_product_brief.py` |
| E7 | Codename dictionary | Text "Aster 7 Pro Max (codename K3)", "K1 = Aster 7", "Project Kestrel" and an unparseable "K9?" | K3 and K1 map to their products with the file named; Kestrel maps to the lineup; K9 is listed as unparsed; a query "Aster 7 Pro Max display" gains "K3", "Pro Max display" gains nothing because it names no product in full, and "K3 panel" gains "Aster 7 Pro Max"; on v2 the dictionary also maps Heron to Aster 6 from the roadmap table | AC-5, spec §7 | `tests/test_product_brief.py` |
| E8 | Track end to end | Fixture package with three files and four questions, fake encoder and reranker, a fixture haystack of 20 documents | S1–S7 and both controls write run files for each mode and wording, readable by the package's `eval/score.py`; a failing system is a failed cell; the report has template sections 1–9 in order, with unit lengths per source and integrity results | AC-2, AC-6 | `tests/test_product_brief.py` |
| E9 | Standalone v2 and v1 | `aster7_v2/` and `aster7/` with their pinned parsers | Package validator reports 0 problems; S1 original wording at 8K is within 5 points of the README BM25 baseline; the codename dictionary holds K0–K3 and Kestrel with their files | AC-2, AC-5 | Spec §8 steps 1–2 |
| E10 | Haystack v2 | The RFC-0002 10M tier, the fixes run's vectors, the reference host | All cells for both wordings; citation validity 100% and no access leaks; host spending within the budget set for the session | AC-2, AC-3, AC-6 | Spec §8 step 3 |
| E11 | Question revision | Fixture package; its questions file changed by one character | Results and report state the questions file's SHA-256, and the hash changes with the file; the negatives section says false confidence is not a decision metric | AC-8 | `tests/test_product_brief.py` |
