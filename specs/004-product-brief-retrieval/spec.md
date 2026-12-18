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
- **FR-4**: Run two controls:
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
- **FR-10**: Every run MUST record the SHA-256 of the package's question file next to the corpus hash, so results show which question and paraphrase revision they used.
- **FR-9**: Register the package in the licence register as an internal generated dataset, with its content hash.

## 5. Non-functional requirements
- **NFR-1**: Retrieval and indexing stay on the CPU, and the track calls no hosted model.
- **NFR-2**: Haystack runs use the reference host for latency and cost. A haystack run on the laptop gives quality results, and its latency is labelled a placeholder. Their cost counts against the RFC-0003 host budget if they run in the same session; otherwise Hemanth sets a separate cap before the run.
- **NFR-3**: No question, wording or gold evidence is used to fit a setting that is then scored on the same question.
- **NFR-4**: The 10M track's units, indexes and results are not changed.

## 6. Acceptance criteria
- **AC-1**: Given a package, when ingest completes, then every unit has a file, span and content hash; no unit comes from `eval/` or the README; parser failures are counted per file type; and table rows keep their label and column headers. (covers FR-1)
- **AC-2**: Given v2, when the track completes, then S1–S7 and both controls have results, or an explicit failed cell, for both modes and both wordings, on all 59 questions. (covers FR-2, FR-3, FR-4)
- **AC-3**: Given a run, when it is scored, then every FR-5 metric has a 95% interval, a paired difference against S1 and improved/worse counts, at 2K and 8K. The budget is counted in tokenizer tokens. (covers FR-5)
- **AC-4**: Given cross-fitting, when tuned systems are scored, then no question's score depends on a setting fitted on that question or its other wording, and each threshold is recorded with its mode, run and fold. (covers FR-6, NFR-3)
- **AC-5**: Given the codename dictionary built at ingest, when it is written, then it maps K1, K2, K3 and Kestrel to their product names, each with the file that states it. (covers FR-3)
- **AC-6**: Given the report, when it is written, then it follows the template order and shows unit lengths per source, cost and latency. (covers FR-7, FR-8)
- **AC-8**: Given a run, when it completes, then its results and report state the question file's hash. (covers FR-10)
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
