---
id: 004-product-brief-retrieval
rfc: RFC-0004
title: Product-brief retrieval track on the Aster 7 package
status: approved
created: 2026-12-18
author: karuturihemanth@gmail.com
requested_by: Hemanth
owner: Hemanth
implemented_by: []
support: []
extends: []
depends_on: []
builds_against: [003-retrieval-fixes-and-paraphrase]
amends: []
approved_by: [karuturihemanth@gmail.com]
---

# Spec: Product-brief retrieval track on the Aster 7 package

## 1. Problem
This repo's share of RFC-0004 §2. Measure whether retrieval returns every source that states a product fact, including stale and conflicting sources, while keeping wrong-product and trap files out. EnterpriseRAG-Bench cannot measure this, because its questions reuse the documents' words and have one right answer.

## 2. Users and context
Hemanth reads the report to decide whether anything beyond BM25 is worth building for product teams. The package is Aster 7 v2, run from its question revision v2.1 (`aster7_v2.1/`, the same corpus as `aster7_v2/`, with paraphrases that keep product and model names): 51 files, about 145,000 tokens and 59 questions, each with an original and a paraphrased wording. Of the 59 questions, 56 are answerable, 17 are conflicts and 3 cannot be answered. Aster 7 v1 (`aster7/`) is a standalone regression check. The haystack is the RFC-0002 10M tier from run `scale-reference-c3-b8b6da9`. The systems are those of RFC-0003.

## 3. User stories
- **US-1**: As the benchmark owner, I want each system scored on every source of a fact, including stale and conflicting ones, so I know whether a product brief built from its results would be complete.
- **US-2**: As the benchmark owner, I want the product files buried in a large unrelated corpus, and asked about in words they do not use, so the result reflects what product teams actually face.
- **US-3**: As the benchmark owner, I want each system compared with BM25 on the same questions, with intervals, so a small package still supports a decision.

## 4. Functional requirements
- **FR-1**: Provide an ingest stage that reads every file of a package with the package's reference parser at its pinned versions:
  - It keeps a table row together with its label and column headers.
  - Each unit keeps its file name, span and the file's content hash.
  - Parser failures are counted per file type, and a file that fails is reported, not skipped silently.
  - The stage never reads the package's `eval/` folder or README, which hold the answers.
- **FR-2**: Run each system in two modes:
  - **standalone**: the package's files alone
  - **haystack**: the package's files added to the RFC-0002 10M tier, which is indexed exactly as in that run

  Every mode runs with both wordings. v1 runs standalone only.
- **FR-3**: Run these systems, each returning a score with every result:
  - S1: BM25
  - S2: hybrid of BM25 and bge-micro passages
  - S3: BM25's top 100 reranked with flat LambdaMART, using the RFC-0003 features
  - S4: hybrid with the RFC-0003 best-passage reranker over the top 20 documents
  - S5: routing cards with fields only, then LambdaMART
  - S6: BM25 with query expansion from a codename dictionary built at ingest. The dictionary is built from statements such as "Aster 7 Pro Max (codename K3)" in the package's files.
  - S7: hybrid of BM25 and Qwen3-0.6B passages at 384 dimensions, the strongest general candidate from RFC-0003. In haystack mode it reuses the fixes run's 10M Qwen3 vectors.
  - S8: S6's codename-expanded query sent to both sides of S7's hybrid
  - S3 + product match: S3 with one more LambdaMART feature, whether a unit names the question's product, another product, or none, using the codename dictionary and model names. Its target is contamination.
  - S7, notes, decks and chat only: S7 with dense vectors only for md, pptx, json, eml and txt files, the rest BM25 only. It is measured for quality against full S7, with embedded tokens as a share of the corpus.
  - S8 and S3 + product match, each in two document-context variants, applied by one rule to every unit in the corpus, package and haystack alike, before indexing and embedding:
    - **Title:** the unit's text starts with its document's title as a person reads it: a connector document's title as given, an uploaded file's name split into words ("Aster6_Product_Brief_2025.pdf" → "Aster 6 Product Brief 2025"). A chat message also keeps its channel.
    - **Title and heading path:** the title, then the path of section headings above the unit where the parser has them: docx heading styles, markdown `#` and Confluence `hN.` headings, PDF lines set larger than the body text, slide titles and sheet names. Unit boundaries are the same as in the title variant; a packed unit takes the path at its first block.
    Each variant is compared, paired, with its counterpart without context and with S1. Evidence, spans and token counts are unchanged.
- **FR-4**: Run these controls, each labelled an upper bound where it uses a hand-written list:
  - BM25 over 256-token windows, the 10M track's splitting
  - S6 with a hand-written codename dictionary, labelled an upper bound
- **FR-5**: Score with the package's matching rule, which takes an allowed file and the anchor as whole words, and count the evidence budget in tokens of the 10M track's tokenizer. Report at 2K and 8K budgets:
  - evidence recall
  - current recall
  - conflict coverage and all values found
  - contamination: the share of answerable questions that return any `must_not` file within the budget
  - false confidence on the questions that cannot be answered, listed per question but not used for decisions: with the method's threshold, top scores barely separate answerable from unanswerable questions, and 3 negatives are too few to measure

  Each comes with a 95% bootstrap interval, paired differences against S1 with intervals, and counts of questions improved and made worse. Slices are by evidence status, file type, question category and trap type.
- **FR-6**: Set tuned settings and the false-confidence threshold by 2-fold cross-fitting. Fit on the odd-numbered questions and score the even, then swap and pool, so every system is scored on all 59 questions. Both wordings of a question stay in the same fold. The threshold is set per mode and per run, never carried across modes.
- **FR-7**: Report the distribution of unit lengths per source (package files and haystack) for each splitting, along with:
  - index size, build time and USD per 1M indexed tokens
  - USD per 1,000 queries
  - p50 and p95 latency
- **FR-8**: Write the report in the order of Hemanth's reporting template. The main result is as RFC-0004 §2 states. Each conclusion follows the method document's decision rules, read through the paired intervals against S1.
- **FR-11**: The report MUST:
  - compare slices against the tested system with the highest paraphrased current recall, among all systems except S1 and the controls
  - give the chat export (JSON) slice as its own table for every system at 2K and 8K
  - end section 9 with takeaways written from the results: each system whose paired interval against S1 excludes zero, by mode and wording, plus contamination and the chat slice
- **FR-10**: Every run MUST record the SHA-256 of the package's question file next to the corpus hash, so results show which question and paraphrase revision they used.
- **FR-9**: Register the package in the licence register as an internal generated dataset, with its content hash.

## 5. Non-functional requirements
- **NFR-1**: Retrieval and indexing stay on the CPU, and the track calls no hosted model. The one exception is an offline measurement of Qwen3-0.6B indexing cost on one self-managed GCP L4 GPU under a US$5 cap (RFC-0004 §7). It reports USD per 1M indexed tokens for the int8 and full-precision weight files, and scores both files with dense and hybrid Qwen3-0.6B on the 10M holdout questions, paired per question, plus int8 on the GPU against int8 on the c3 CPU. Those scores judge the weight file only and are not system results. Every run record states its Python version, installed packages, lockfile hash and uncommitted tracked files.
- **NFR-2**: Haystack runs use the reference host for latency and cost. A haystack run on the laptop gives quality results, and its latency is labelled a placeholder. Their cost counts against the RFC-0003 host budget if they run in the same session; otherwise Hemanth sets a separate cap before the run.
- **NFR-3**: No question, wording or gold evidence is used to fit a setting that is then scored on the same question.
- **NFR-4**: The 10M track's units, indexes and results are not changed.

## 6. Acceptance criteria
- **AC-1**: Given a package, when ingest completes, then every unit has a file, span and content hash; no unit comes from `eval/` or the README; parser failures are counted per file type; and table rows keep their label and column headers. (covers FR-1)
- **AC-2**: Given v2, when the track completes, then S1–S8, S3 + product match, the selective S7, the two document-context systems and the controls have results, or an explicit failed cell, for both modes and both wordings, on all 59 questions. (covers FR-2, FR-3, FR-4)
- **AC-3**: Given a run, when it is scored, then every FR-5 metric has a 95% interval, a paired difference against S1 and improved/worse counts, at 2K and 8K. The budget is counted in tokenizer tokens. (covers FR-5)
- **AC-4**: Given cross-fitting, when tuned systems are scored, then no question's score depends on a setting fitted on that question or its other wording, and each threshold is recorded with its mode, run and fold. (covers FR-6, NFR-3)
- **AC-5**: Given the codename dictionary built at ingest, when it is written, then it maps K1, K2, K3 and Kestrel to their product names, each with the file that states it. (covers FR-3)
- **AC-6**: Given the report, when it is written, then it follows the template order and shows unit lengths per source, cost and latency. (covers FR-7, FR-8)
- **AC-8**: Given a run, when it completes, then its results and report state the question file's hash. (covers FR-10)
- **AC-9**: Given a run with S7 ahead on paraphrased current recall, when the report is written, then its slices compare against S7, the chat slice has its own table, and section 9 lists each system whose interval against S1 excludes zero. (covers FR-11)
- **AC-10**: Given a corpus, when document-context units are built, then every unit's index and embedding text begins with its document's readable title (plus the channel for a chat message), and in the heading variant with the heading path above it; evidence, spans and token counts are unchanged; a haystack unit is treated by the same rule as a package unit; and the 10M track's own units and results are not changed. (covers FR-3, NFR-4)
- **AC-7**: Given the licence register, when the track runs, then the package is listed as an internal generated dataset whose content hash matches the files ingested. (covers FR-9)

## 7. Failure behaviour
- A file the parser cannot read is a failed unit source, counted by file type. The other files keep their units.
- A system that fails in one mode and wording is a failed cell with its reason, and the other cells keep their results.
- If a haystack run would exceed its host cap, it stops and the report marks haystack results incomplete.
- A codename statement that cannot be parsed leaves that codename out of the dictionary, and the report lists it.

## 8. Manual test
1. Run the standalone command from the plan on v2. Check that the S1 original-wording row at 8K matches the package README's BM25 baseline within a few points, since budgets are now counted in real tokens.
2. Open the codename dictionary and check K1, K2, K3, K0 and Kestrel against the PRD.
3. On the reference host, run the haystack command and open the report. Confirm the paired differences against S1, the false-confidence threshold per mode, and that one returned unit matches its file and span.

## 9. Out of scope
As RFC-0004 §9.

## Changes
- 2026-12-18: FR-5 contamination uses the package scorer's definition (share of answerable questions returning any `must_not` file), as the method document states.
- 2026-12-18: False confidence is listed but is not a decision metric. Hemanth is regenerating the v2 paraphrases so they keep product and model names, and runs record the question file's hash (FR-10).
- 2026-12-18: Runs use `aster7_v2.1/`: v2's corpus unchanged, with paraphrases that keep product and model names and eight originals that now name the product. v2 paraphrased results are superseded.
- 2026-12-18: S7 hybrid with Qwen3-0.6B is added. A chat message is its own unit, with its channel, as the package's extract.py reads it. A laptop haystack run counts for quality, with latency as a placeholder until the reference host run.
- 2026-12-18: S8, S9, S3 with product match and a notes, decks and chat-only S7 are added; report fixes (FR-11); Qwen3 GPU indexing cost measured offline under a US$5 cap.
- 2026-12-18: S9 is split. S9a uses only ingest-built terms, including glossary "ACRO: definition." lines such as the PRD's Appendix C. S9b adds the config synonym list and is an upper-bound control (Hemanth).
- 2026-12-18: S9a and S9b are dropped: ingest-built acronyms and shorthand fired on 116 of 118 questions yet matched S6 on every 8K haystack cell, and even the synonym upper bound added 1.3 points. Document context is added to S8 and S3 + product match, aimed at contamination from units that do not name their product (Hemanth).
- 2026-12-18: Document context follows one rule for every unit, haystack included, so the package is not favoured. The first-line rule is dropped: the title variant uses the readable title only, and a second variant adds the section heading path where the parser has it (Hemanth).
- 2026-12-18: NFR-1: the GPU run also scores the int8 and full-precision Qwen3-0.6B files on the 10M holdout questions, paired per question, and int8 on the GPU against int8 on the CPU, so a faster file that retrieves worse is not counted as a saving; these judge the weight file, not a system. Every run record states its environment, since a host that swaps a dependency cannot be reproduced from the commit alone (Hemanth).
