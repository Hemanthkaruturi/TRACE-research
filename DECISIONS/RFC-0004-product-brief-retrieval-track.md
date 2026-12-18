---
id: RFC-0004
title: Product-brief retrieval track on the Aster 7 package
status: approved
classification: internal
signoffs_required: 1
approvers: [Hemanth]
requested_by: Hemanth
request_source: "Product-brief retrieval evaluation: method and procedure" (Hemanth, 2026-12-18) and the review of it
owner: Hemanth
supersedes: []
related_rfcs: [RFC-0002, RFC-0003]
author: karuturihemanth@gmail.com
created: 2026-12-18
approved_by: [karuturihemanth@gmail.com]
---

# RFC-0004 — Product-brief retrieval track on the Aster 7 package

## 1. Summary
Add a second evaluation track next to the EnterpriseRAG-Bench runs. It measures whether retrieval returns every source that states a product fact, including stale and conflicting sources, while keeping wrong-product files out.

The track uses Hemanth's generated Aster 7 package, version 2 (`aster7_v2/`: 51 files, about 145,000 tokens, 59 questions). Its facts are buried inside long documents. Version 1 (`aster7/`: 20 files, 44 questions, the same facts) stays as a small standalone regression check. The track runs six systems in two corpus modes:
- standalone (the 51 files alone)
- haystack (the 51 files added to the RFC-0002 10M tier)

Each mode runs with original and paraphrased wording. Decisions rest on paired differences against BM25. The method is Hemanth's document "Product-brief retrieval evaluation: method and procedure", with the corrections agreed in §3.

## 2. The need
**User scenario:** Hemanth must decide whether anything beyond BM25 is worth building for product teams. EnterpriseRAG-Bench cannot show the problems they actually hit:
- the same fact stated differently across formats
- stale values still in circulation
- codenames
- near-identical previous products
- askers who don't use the documents' words

At 10M tokens, BM25 reached 94.0% recall at 8K, against a 96.9% per-question oracle.

**Done means:** A report in the format of Hemanth's reporting template. For each system and mode, with both wordings, it gives:
- current recall, all values found, evidence recall and contamination, each with a 95% interval
- paired differences and improved/worse counts against BM25
- slices, failure analysis, cost and latency

The paraphrased haystack run is the main result.

## 3. Interview record
| # | Question | Answer | Effect |
| --- | --- | --- | --- |
| 1 | Where does the package live, and how is it maintained? | In `aster7_v2/` (and `aster7/` for v1), excluded from lint, type checks and pytest. It changes only through its generator scripts followed by the validator. Parser versions are pinned in each package's `requirements.txt`. | Confirmed. Done 2026-12-18: v1's pinned versions give 222 units and reproduce its README baseline. v2's give 7,126 units, 0 validator problems, and reproduce its README baseline to three decimals. |
| 2 | How are documents split for this track? | Table-aware splitting, so a table row stays with its label and column headers, measured as a component. BM25 also runs once with the 10M track's 256-token windows as a control. The 10M track is unchanged. | Confirmed |
| 3 | How are the 51 files read into the haystack? | With `aster7_v2/eval/extract.py` as the reference parser, reported as a component, with parser failures recorded per file type. Docling may be tried later. | Confirmed |
| 4 | What counts toward the evidence budget? | Real tokens from the 10M runs' tokenizer, everywhere, including the scorer. | Confirmed |
| 5 | How are pass targets and statistics used? | Absolute targets stay proposals. Decisions rest on paired differences against BM25, with intervals and improved/worse counts. In v2 one question moves evidence recall and contamination by 1.8 points, current recall by 2.6, all values found by 5.9 and false confidence by 33. | Confirmed |
| 6 | How are tuned systems scored without leakage? | 2-fold cross-fitting: tune on the odd questions and score the even, then swap and pool. Every system, BM25 included, is scored on all 59 questions, with all 17 conflict questions. | Confirmed. Replaces the doc's even-half reporting. |
| 7 | How is the false-confidence threshold set? | Per mode and per run, from the answerable questions in the tuning fold. Never carried across modes. | Confirmed. Replaces the doc's standalone threshold. |
| 8 | Where does the codename dictionary come from? | Built automatically at ingestion from statements such as "Aster 7 Pro Max (codename K3)", which appear in the PRD and the draft PRD. The spec-sheet CSV uses only K1–K3. A hand-written dictionary, if run, is labelled an upper bound. | Confirmed |
| 9 | What does the scorer need? | 95% intervals, a score per result, paired differences, improved/worse counts, slices by status, file type and trap type, and latency and cost fields. | Confirmed |
| 10 | How is the package registered? | As an internal generated dataset in the licence register. | Confirmed |
| 11 | Is the package committed? | Yes, `aster7/` is committed so scores can be reproduced from the exact files. | Confirmed 2026-12-18 |
| 12 | Do mixed unit lengths bias BM25? | They can: short table rows may gain from length normalisation alone. Report unit lengths per source and keep the 256-window control. | Confirmed |
| 13 | Which package version is primary? | v2. Long documents make splitting and the evidence budget matter, and standalone runs at 2K and 8K become meaningful, since 8K is about 5% of the corpus. v1 runs standalone only, as a regression check. | Confirmed 2026-12-18 |

### Read-back
- **Confirmed:**
  - The six systems in the method document, S1–S6. S2 is corrected to "hybrid with bge-micro passages", since 10M dense already scores each document by its best passage.
  - The two modes, both wordings, the four primary metrics and the reporting template.
  - The corrections in rows 2–9.
- **Tensions:** The method document asks for the 10M track's unitization and for table-aware splitting. Row 2 resolves this: table-aware splitting is the default, with a BM25 control.
- **Open decisions:** None.
- **Docs to update after approval:** ARCHITECTURE.md (the second track, its ingest and scorer), CODEMAP.md, the licence register, and the method document's S2 description and threshold and tuning sections.

## 4. Proposal
- **Ingest.**
  - The 51 files are read with the reference parser at its pinned versions and split table-aware. Each unit keeps its file name, span and version, as in the 10M runs.
  - In haystack mode the units are added to the RFC-0002 10M tier, which is indexed exactly as before.
  - Parser failures are counted per file type.
- **Systems:**
  - S1: BM25
  - S2: hybrid with bge-micro
  - S3: BM25 top-100 with flat LambdaMART, as in RFC-0003
  - S4: hybrid with the best-passage reranker over the top 20 documents, as in RFC-0003
  - S5: routing cards with fields only, with LambdaMART
  - S6: BM25 with the ingestion-built codename expansion

  Every system returns a score with each result.
- **Scoring.** The package's scorer is extended as row 9 lists. It counts budget in real tokens. Tuned settings and the false-confidence threshold come from the other fold under 2-fold cross-fitting. The EnterpriseRAG-Bench questions are not scored in haystack mode.
- **Unit lengths.** The product files are split into table rows while the haystack keeps 256-token windows, so units of very different lengths share one BM25 index, and short rows can gain from length normalisation alone. The report gives unit-length distributions per source and keeps the 256-window BM25 control.
- **Controls:**
  - BM25 with 256-token windows (row 2).
  - The hand-written codename dictionary, as an upper bound only.
- **Reporting.** Hemanth's template in its stated order. Decisions follow the method document's decision rules, read through paired intervals against BM25.

## 5. Alternatives considered
- **Use only EnterpriseRAG-Bench.** Its questions reuse document wording and have one right answer, so it cannot measure conflicts, staleness, codenames or contamination.
- **Report tuned systems on the even half only.** That shrinks the conflict questions to 6 and stops BM25 and tuned systems from being compared on the same questions. Cross-fitting keeps all 59.
- **Parse with Docling first.** That adds a dependency before the reference parser's failures are known. Kept as a later comparison.

## 6. Risks and objections
- **The package is small, with 56 answerable questions and 17 conflicts.** Most differences under about 4 points, and under about 12 points for all values found, will not be distinguishable. Decisions therefore need intervals that exclude zero, and absolute targets are not decision rules.
- **One author wrote both documents and questions,** which tends to make retrieval easier. The method document's extensions (blind questions, more products) address this; they are out of scope here.
- **Generated text is cleaner than real team writing,** so parser results may overstate real-world performance. Parser failures are reported per file type.
- **The 51 files are about 1.4% of the 10M haystack.** Tier-level indexing statistics barely change. Indexing cost is reported for the combined corpus.
- **Scoring the paraphrased wording leaks nothing into tuning,** because cross-fitting folds are by question, so both wordings of a question sit in the same fold.

## 7. Impact
**Repos touched:** `memondemand`. This reuses the RFC-0002 10M tier and the RFC-0003 systems, and adds an ingest path for office, PDF and email files, plus the track's scorer.

**Constitution check:**
- Retrieval and indexing stay on CPU.
- The package is fictional, generated data, registered as an internal dataset.
- Every returned unit keeps its source file, span and version hash.
- Citation and access-control persona checks run on the haystack runs exactly as in the 10M runs.

**Cost / performance / security notes:**
- **Standalone runs** take minutes on the laptop (about 145,000 tokens).
- **Haystack runs** reuse the 10M tier on the reference host. Their compute falls within the RFC-0003 host budget if run in the same session, and otherwise under a separate cap Hemanth sets at the time.
- **No hosted models.** The track itself calls none; the paraphrased wording is part of the package.
- **GPU indexing cost (amended 2026-12-18).** Qwen3-0.6B indexing is also timed on one self-managed GCP L4 GPU, spot, as an offline cost measurement: USD per 1M indexed tokens against the c3 CPU host. Serving and every benchmark result stay on the CPU. Because the CPU runs use the int8 weight file, the GPU run also scores the int8 and full-precision files on the 10M holdout questions, paired per question, so a cheaper file that retrieves worse is not counted as a saving; that check informs the choice of weight file and is not a system result. Each run record states its environment (packages, lockfile, uncommitted files), since a host that swaps a dependency cannot be reproduced from the commit alone. Cap: US$5.
- **Reporting:** index size, build time, USD per 1M indexed tokens, USD per 1,000 queries, and p50 and p95 latency.

## 8. Cross-repo contract (only if classification is `api`)
N/A, internal.

## 9. Out of scope
- The method document's extensions:
  - blind questions
  - more products
  - harder formats
  - a real-world sample
  - double annotation
- Choosing which conflicting value is correct, and writing the brief.
- The full corpus.
- Changing the 10M track's unitization or results.

## 10. Open questions
_None._

## Changes
- 2026-12-18: Version 2 of the package (`aster7_v2/`) becomes primary, with v1 as a standalone regression check (row 13); question counts and per-question points updated.
- 2026-12-18: Systems added after the first results: S7 (hybrid with Qwen3-0.6B), S8 (S6 + S7), S9a (S6 + acronyms and model shorthand built at ingestion, including glossary definitions), S9b (S9a + a config synonym list, an upper bound only, since it was written after the evidence had been read) and S3 with a product-match feature, aimed at contamination. Qwen3 indexing cost is measured on one GCP L4 GPU under a US$5 cap, as an offline cost measurement only (Hemanth)
- 2026-12-18: The GPU run also checks that int8 Qwen3-0.6B retrieves as well as full precision on the 10M holdout questions, and run records state their environment (Hemanth)
- 2026-12-18: S9a and S9b are dropped; acronym and shorthand expansion matched S6 on every 8K haystack cell. Document context (the file name split into words and the document's first line) is added to S8 and S3 + product match. S8 is the leading default candidate. On EnterpriseRAG-Bench the codename extractor finds no codename at 10M or 20M, so S8's expansion leaves every query unchanged and S8 equals the RFC-0003 hybrid Qwen3 row of the fixes run (runs/fixes-e795fae); that row is S8's EnterpriseRAG-Bench result and needs no rerun. A test of aliases that EnterpriseRAG-Bench does contain belongs to RFC-0005 (Hemanth)
- 2026-12-18: Document context is one rule for every unit, package and haystack alike, as every uploaded file would get it in the product: the readable title, and as a second variant the section heading path where the parser has it. Haystack units already start with their titles, so only the 2,900 of 42,723 10M units under a markdown or Confluence heading need new vectors, on the CPU (Hemanth)
- 2026-12-18: S8 with title context is the default candidate, and heading paths stay out of it. A failure analysis (runs/product-haystack-v21-1a54f7b-c3/failure-analysis-headings.md) found that the heading variant's 8K losses come from a few long, well-structured files filling the budget: their level-1 heading repeats the document title, and fewer distinct files reach the budget (12.4 against 14.2 per question). No unit it promoted shared a section with the evidence it displaced. Two generic fixes are recorded for a later round, not tested now: drop a level-1 heading that repeats the title, and cap the share of the budget any one file can take. No more system variants run on this package; confirmation moves to other domains (RFC-0006) (Hemanth)
