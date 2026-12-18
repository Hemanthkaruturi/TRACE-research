---
id: 004-product-brief-retrieval
spec: spec.md
spec_version: 18c8018f3d3ed6d7eb7c55d5fe0010031f3ff40fa969a93a2264604e93161102
created: 2026-12-18
---

# Plan: Product-brief retrieval track on the Aster 7 package

## 1. Approach
- **Reading files (FR-1).**
  - A connector reads each package file with the same libraries, pinned versions and rules as the package's `eval/extract.py`. It returns typed blocks instead of flat strings: paragraph, table row with its table's header row, slide notes, PDF page, CSV row, chat message, or email part.
  - A parity test checks that the block texts equal `extract.py`'s units for every file, so the reference parser stays the definition.
  - Each file becomes one document. The document ID is the file name, the source is the file type, and the text is the blocks joined by blank lines, so every unit's span resolves against it.
  - The package's `corpus/` folder is the only one read.
- **Table-aware splitting (FR-1, FR-7).**
  - Each table row is its own unit. Its evidence is the row; its index text is the file name, then the header row, then the row, so the row label and column headers stay with the value.
  - Other blocks are packed in order into units of up to 256 tokens without splitting a block. A block longer than 256 tokens is cut into 256-token windows, as `unitize` does.
  - The 256-window control applies `unitize` unchanged to the same documents.
  - The 10M track's units are untouched (NFR-4).
- **Corpus modes (FR-2).**
  - Standalone uses the package units alone.
  - Haystack appends the package units after the RFC-0002 10M tier's units, which come from the tier membership recorded in `scale-reference-c3-b8b6da9` and `unitize` at the 10M settings.
  - Haystack bge-micro vectors reuse the 10M vectors saved by the RFC-0003 fixes run (`<fixes run>/10M/bge-micro.npy`). Only the package units are embedded, and the reported build cost includes the reused part, as in `build_reusing`.
- **Systems (FR-3, FR-4).**
  - `TierSuite` gains an optional unit list, so its BM25, dense, hybrid and fields-only card builders run unchanged over package or haystack units.
  - S4 reuses the RFC-0003 best-passage reranker, which moves to `passage_rerank.py` as `rerank_best_passages`.
  - S3 reuses `FlatRanker`. S5 reuses `TierSuite.cards_variant`.
  - Package documents get routing cards from the same GLiNER field extraction and date parsing as RFC-0002, with an empty gist. Haystack documents reuse the RFC-0002 run's recorded cards, as in RFC-0003.
  - S6 and its control use a pure function. It adds a query's codenames, and the product names those codenames map to, to the BM25 query.
- **Codename dictionary (FR-3).**
  - A pure function reads the package documents for patterns such as "<product> (codename <C>)", "<C> = <product>" and "codename <C>: <product>", and returns each codename with its product and the file that states it.
  - The hand-written control dictionary (Kestrel, K0–K3, Heron) lives in `config/product_brief.py` and is labelled an upper bound.
- **Cross-fitting (FR-6, NFR-3).**
  - Questions split by the parity of their number: Q01 is odd.
  - S3 and S5 train on both wordings of the tuning fold's questions. The gold documents are every allowed evidence file, and the cohort's held-out side is the scored fold.
  - The false-confidence threshold is the 10th percentile of top-1 scores on the tuning fold's answerable questions, separately for each system, mode and wording run, then applied to the scored fold. The other fold is scored with the roles swapped, and the two folds are pooled.
  - S1, S2, S4, S6 and the controls have no fitted settings apart from the threshold.
- **Scoring (FR-5).**
  - A pure scorer reproduces `eval/score.py`'s matching, normalisation and metric definitions. Two changes: the budget counts bge-micro tokenizer tokens of each returned unit's evidence text, and the scorer reads result scores.
  - Intervals use `core.retrieval.scale.interval` (1,000 bootstrap replicates, seed from config) over questions. Paired differences against S1 use `paired_difference`. Improved and worse counts compare per-question values.
  - Slices are by category group, evidence status, file type of the evidence item, and trap type. Trap type is mapped from the `must_not` file name: previous generation, tablet, laptop, accessories, competitor, room booking, duplicate.
  - Budgets are 2,000 and 8,000 tokens in both modes.
- **Failure categories (spec §8 and the method document).** Each missed evidence item is assigned by the first rule that holds:
  - **parsing:** the anchor is not in the file's extracted text
  - **unitization:** it is in the text but in no single unit
  - **codename gap:** the matching unit contains K0–K3 or Kestrel and the question has none of them
  - **budget crowding:** the matching unit ranks within twice the budget
  - **vocabulary gap:** none of the above

  Contamination cases are tagged by trap type. Label issues are left for Hemanth.
- **Reporting (FR-7, FR-8).** A connector writes the method document's template sections 1–9 in order, with:
  - the main table with primary metrics, intervals and paired differences against S1, led by paraphrased haystack at 8K
  - unit-length percentiles (p10, p50, p90, max) per source and splitting
  - cost and latency, from `resource_metrics` and the RFC-0002 rate card
  - citation validity, checked with `Unit.resolves` on every returned unit
  - the persona access audit on haystack runs, as in the 10M runs. Package files are visible to every persona.
- **Question revision (FR-10).** `read_package` hashes `eval/questions.jsonl`; the hash goes into `results.json` and the report's setup section. False confidence stays in the negatives section, labelled as not a decision metric (FR-5).
- **Licence register (FR-9).** `config/sources.py` gains an entry for each package: name, folder, the fixed SHA-256 of its `corpus/` folder, its licence ("internal, fictional, generated by Hemanth") and its kind ("internal generated dataset"). Ingest refuses a package whose hash does not match.
- **Running.** Commands: `--benchmark product --phase standalone --package aster7_v2` and `--phase haystack --package aster7_v2 --baseline <RFC-0002 run> --vectors <fixes run>`. v1 runs standalone only. Standalone runs on the laptop. Haystack runs on the reference host straight after the RFC-0003 fixes phase, in the same session (NFR-2).

## 2. Affected modules and files
| Role folder | Files | Change |
| --- | --- | --- |
| `core/retrieval` | `product_brief.py` (new) | Package questions and evidence, anchor matching, token-budget scoring, cross-fitting folds, threshold, slices, failure categories. (FR-5, FR-6) |
| `core/retrieval` | `codenames.py` (new) | Codename dictionary from document text, and query expansion. (FR-3) |
| `core/retrieval` | `corpus.py` | Add `table_units` for table-aware splitting. (FR-1) |
| `connectors/corpus` | `product_package.py` (new) | Read package files into typed blocks and documents, count parser failures, check the content hash, read questions. (FR-1, FR-9) |
| `connectors/search` | `fixes_reference.py` | `TierSuite` takes optional units; `_rerank` becomes public. (FR-3) |
| `connectors/search` | `product_track.py` (new) | Build S1–S6 and the controls per mode, run cross-fitting, return per-question results. (FR-2–FR-6) |
| `connectors/search` | `product_runner.py` (new) | Build the standalone and haystack modes, load models, score every cell, write run files. (FR-2, FR-5, FR-7) |
| `connectors/search` | `passage_rerank.py` (new) | The best-passage reranker, moved out of `fixes_reference.py` so both tracks share it. (FR-3) |
| `connectors/search` | `scale_reference.py`, `flat_ranker.py` | `field_card` and `dense_scores` become shared functions. (FR-3) |
| `core/retrieval` | `scale.py` | The citation and persona audit becomes `audit_hits`, shared by both tracks. (FR-7) |
| `connectors/results` | `product_report.py` (new) | Report in template order. (FR-7, FR-8) |
| `config` | `product_brief.py` (new), `sources.py` | Budgets, folds, threshold percentile, hand-written dictionary; package licence entries. (FR-4, FR-9) |
| `.` and `entrypoints/cli` | `brief_track.py` (new), `app.py`, `pilot.py` | `product` benchmark with `standalone` and `haystack` phases. |
| `tests` | `test_product_brief.py` (new) | Evals E1–E10. |

The dependencies `python-docx==1.2.0`, `python-pptx==1.0.2`, `openpyxl==3.1.5` and `pypdf==6.17.0` are added with `uv add`, matching the package pins.

## 3. Data model and migrations
None. Run folders hold:
- `units.jsonl`: per mode and splitting, with lengths
- `codenames.json`
- `runs/<system>-<mode>-<wording>.jsonl`: one line per question, results in rank order, each with file, span, text and score, in the package's run-file format
- `results.json`
- `report.md`

## 4. Interfaces and contracts
- `read_package(folder) -> Package`: documents, blocks, parser failures and questions.
- `table_units(documents, blocks, offsets, size=256) -> list[Unit]`
- `codenames(documents) -> dict[str, Codename]`
- `score_run(questions, results, budget, tokens) -> QuestionScores`
- `cross_fit(questions) -> tuple[Fold, Fold]`
- `false_confidence_threshold(top_scores) -> float`

The run files can be read by the package's `eval/score.py` unchanged, so every number can be recomputed. Its four-characters-per-token budget will differ slightly from the token budget.

## 5. Failure modes and edge cases
- **A parser exception on one file** is recorded as a failure for that file type and the file is left out (spec §7).
- **A content-hash mismatch** stops ingest before indexing.
- **A table without a header row**, such as a CSV whose first row is data, keeps the row alone as index text.
- **A cross-fitting fold whose training questions give LambdaMART fewer than three mixed-label queries** raises the existing `ValueError`, recorded as a failed cell (spec §7).
- **A haystack run without the saved 10M vectors** embeds everything and reports the full build cost.
- **A host budget overrun** stops the run between systems, as in RFC-0003.

## 6. Test strategy
- Pytest on small fixtures written in the test (one docx, xlsx, pptx, csv, eml, json and md), for:
  - block parity with the reference extractor's rules
  - table-aware units
  - scorer parity with `eval/score.py` on a fixed run
  - fold and threshold rules
  - codename parsing
- `aster7_v2/` itself is read only by an integration eval (E9), which runs the package's own validator and smoke test.
- Fakes stand in for the encoder and reranker, as in `tests/test_fixes.py`.
- Manual: the spec §8 steps on the laptop and the reference host.

## 7. Rollout and rollback
New phases only. The 10M and 20M tracks and their results are unchanged (NFR-4). Rollback is removing the `product` benchmark choice.

## Amendment (2026-12-18): v2.1, S7, chat units
- `--package aster7_v2.1` is the default; its corpus hash equals v2's, and the run records the question file hash.
- S7 comes after S6 so S1–S6 keep their numbers. Haystack mode loads `<vectors>/10M/{bge-micro,qwen3-0.6b}.npy`, both from the fixes run, keyed by unit; a missing file stops the run before indexing.
- The JSON reader gives each message its channel as its header, so `table_units` makes one unit per message, indexed with the channel, as for table rows.
- Laptop haystack: the 10M Qwen3 vectors are copied from the VM's finished 10M tier; latency is reported as a placeholder.

## Amendment (2026-12-18): S8, S9, product match, selective S7, report fixes, GPU cost
- **S8.** `suite.hybrid` over BM25 and Qwen3 dense, both given `book.expand(query)`.
- **S9a and S9b.** A new `core/retrieval/expansion.py` builds an acronym map at ingest from glossary definitions in running text ("GA: general availability. EOS: end of sale.") and "long form (ACRO)" / "ACRO (long form)" patterns, keeping an acronym only when it has one long form. S9a uses only these and model shorthand. S9b adds the synonym list in `config/product_brief.py` and is labelled an upper bound. The query adds the long form of each acronym it contains, the acronym of each long form, and the synonyms of each attribute word. The terms used per question go into the run file, and the report lists the dictionary.
- **Product match.** `flat_features` gets one more column: +1 when the unit names the question's product (by model name or codename), −1 when it names only another product, 0 when it names none. S3 + product match trains with it; S3 stays as is.
- **Selective S7.** The dense side scores only units from md, pptx, json, eml and txt files; other units get no dense rank, so fusion leaves them to BM25. Embedded tokens are reported as a share.
- **Report (FR-11).** `best_system` takes every tested system except S1 and the controls. A chat-slice table per system at 2K and 8K. Section 9 lists each interval that excludes zero, per mode and wording, then contamination and the chat slice.
- **GPU cost.** A spot `g2-standard-4` (one L4) in a zone with quota, with the same ONNX model on the CUDA execution provider, embedding the 10M tier units. It embeds with both the int8 and the full-precision file, records wall time and the hourly price, keeps both matrices, and scores dense and hybrid Qwen3-0.6B with each on the 10M holdout questions; then it is deleted. The CPU cost and per-question scores come from the fixes run. The GPU host installs `onnxruntime-gpu` and the CUDA 13 libraries in place of `onnxruntime`, outside the lockfile; the run record lists them through `connectors/results/environment.py`.

## Amendment (2026-12-18): document context; S9 dropped
- **S9a and S9b removed.** Their systems, the acronym and shorthand builders in `core/retrieval/expansion.py`, and `ATTRIBUTE_SYNONYMS` in `config/product_brief.py` are deleted; `ProductMatch` stays. Earlier runs keep their results.
- **Document context.** `table_units` takes an optional context per document. The runner builds it as `_spaced(file name without extension)` plus the document's first line, capped at 20 words, and puts it where the raw title now goes in `index_text`, before the header row or channel. Evidence, spans and token counts for the budget are unchanged, so scoring is unaffected. A second unit set, BM25 index and Qwen3 matrix are built for package units only; in haystack mode the 10M units and vectors are shared unchanged.
- **Systems.** S8 and S3 + product match run over the context units; the report pairs each with its counterpart without context.

## Amendment (2026-12-18): one context rule for every unit; heading path
- **Title.** `readable_title(doc)` gives a connector title as is and a file name split into words. Haystack units already start with their titles, so under this variant they are unchanged and reuse the fixes run's vectors.
- **Heading path.** Parsers mark heading blocks with a level: docx `Heading N` and `Title` styles, markdown `#`, PDF lines whose font size exceeds the page's most common size (larger is higher), a slide's title shape, an xlsx sheet name. Haystack documents get their outline from markdown `#` and Confluence `hN.` lines. `heading_path(outline, start)` returns the headings above a unit, capped at three levels. Index text is title, then the path joined by " > ", then the header row or channel and the text.
- **Vectors.** A unit reuses a vector only when its index text is identical to the one the vector was built from, so the 2,900 haystack units under a heading and the package units are embedded again on the CPU (about 650K haystack tokens).
- **Systems.** S8 and S3 + product match, each with title context and with title and heading path context: four systems, compared in the report's document-context table with their counterparts without context.

