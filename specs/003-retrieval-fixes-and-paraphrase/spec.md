---
id: 003-retrieval-fixes-and-paraphrase
rfc: RFC-0003
title: Retrieval fixes, flat learned ranking and paraphrased questions
status: approved
created: 2026-12-18
author: karuturihemanth@gmail.com
requested_by: Hemanth
owner: Hemanth
implemented_by: []
support: []
extends: [002-retrieval-benchmark-scale]
depends_on: []
builds_against: []
amends: []
approved_by: [karuturihemanth@gmail.com]
---

# Spec: Retrieval fixes, flat learned ranking and paraphrased questions

## 1. Problem
This repo's share of RFC-0003 §2: rerun the 10M and 20M comparisons with the corrected reranker input, a stronger embedder, a flat learned ranker and no gists or entity resolution, on both the original and paraphrased holdout questions, and show results by word overlap.

## 2. Users and context
Hemanth reads the report to decide whether anything beyond BM25 is worth building. The tiers, cohorts, citation rules and budgets are those of the RFC-0002 reference run `scale-reference-c3-b8b6da9`, whose artifacts stay the baseline. The run takes place on the reference CPU host described in RFC-0003 §7.

## 3. User stories
- **US-1**: As the benchmark owner, I want the reranker and dense retrieval tested in a fair configuration so a negative result is not a setup error.
- **US-2**: As the benchmark owner, I want every method measured on questions that do not reuse the document's words so I know whether BM25's lead survives a vocabulary gap.

## 4. Functional requirements
- **FR-1**: Provide a paraphrase stage. For each of the 400 holdout questions, it MUST compute the content words the question shares with its gold documents. It asks the rewriting model to keep names, dates, numbers and constraints verbatim and avoid the other shared words, without showing it any document. A second model judges each rewrite against the original question and gold answer under the rejection rules of RFC-0003 §4. A rewrite whose other content words repeat the original at or above the RFC-0003 §4 threshold is rejected without a model call. The stage records:
  - each rewrite and its verdict
  - the shared words and the overlap after rewriting
  - the provider, model and cost
  - a random review sample of 40 rewrites for Hemanth
- **FR-2**: Provide a reference stage for the 10M and 20M tiers that MUST reuse the RFC-0002 run's tier membership and cohorts. It runs every variant on the original holdout questions and on the rewrites that passed the check. The variants are:
  - BM25
  - dense and hybrid retrieval with bge-micro and Qwen3-Embedding-0.6B
  - the RFC-0002 reranker setting
  - the corrected reranker: the best passage of each of the top 20 documents, read in full with the query
  - flat LambdaMART over BM25's top 100
  - routing cards with fields only and LambdaMART
- **FR-3**: The flat learned ranker MUST use only these features:
  - BM25 score
  - dense score
  - query–passage word overlap
  - field matches
  - source type
  - document date where one was extracted

  It trains only on the labelled questions of the original 100-question sample. The report records the training size and the date coverage.
- **FR-4**: The default pipeline MUST build no gists and resolve no entities. Field extraction for routing cards MAY reuse the fields recorded in the RFC-0002 run, with that run named as their source.
- **FR-5**: Every report MUST split the labelled questions into thirds by shared content-word fraction, using cut points fixed from the original questions. It shows recall at the 8K budget and nDCG@10 for each third, variant and question set, with 95% intervals. Paired intervals compare paraphrased with original questions, and each variant with BM25.
- **FR-8**: Given Hemanth's review decisions for a sample of rewrites, the report MUST show each variant's paraphrased recall at 8K and nDCG@10 on the accepted rewrites only, with 95% intervals and paired differences against the same questions in original wording and against BM25. These accepted-only results are the ones decisions rest on. The rest of the checker-passed rewrites are reported separately and labelled unreviewed. A finished run's report can be rewritten with the decisions without rerunning retrieval.
- **FR-6**: Each variant MUST keep the reporting of RFC-0002 spec 002 FR-3 and FR-8, which covers metrics, latency, build and serving cost, the citation and access audits, and provenance. The report states whether the corrected reranker meets the rule in RFC-0003 §4.

- **FR-7**: On the 10M tier only, the reference stage MUST also run bge-micro dense retrieval with 128-, 256- and 384-token passages carrying their document's title and source type, and 256-token passages carrying the title only, each read in full by the encoder. The report shows each probe's difference from the RFC-0002 dense setting and the share of passages longer than the encoder cap. The probe runs on the original holdout questions, is reported next to the RFC-0002 dense setting, and is not used to choose any other variant.

## 5. Non-functional requirements
- **NFR-1**: Retrieval and indexing stay on the CPU. OpenRouter is used only for paraphrasing and checking. That stage stops before any request whose worst-case cost would take its total past US$2, separately from the teacher's US$10.
- **NFR-2**: Reference host spending for this feature stays within US$20. A variant that fails or is stopped leaves the completed variants' results intact.
- **NFR-3**: Holdout questions and their rewrites MUST NOT be used for training or for choosing settings.

## 6. Acceptance criteria
- **AC-1**: Given the 400 holdout questions and their gold documents, when the paraphrase stage completes, then every question has a rewrite or a recorded failure. Each rewrite has a verdict, its reuse of the original and before/after overlap, the cost total is at or below US$2, and a 40-item review file exists. (covers FR-1, NFR-1)
- **AC-2**: Given the RFC-0002 tiers and the paraphrase output, when the reference stage completes, then each variant in FR-2 has results at 10M and 20M on both question sets, or an explicit failed cell. The tier and question IDs match the RFC-0002 run. (covers FR-2, FR-6)
- **AC-3**: Given the development and holdout cohorts, when the flat ranker trains, then only development questions contribute labels, and only the FR-3 features are used. (covers FR-3, NFR-3)
- **AC-4**: Given a reference run, when it completes, then no gist or entity-resolution step ran and the field source is recorded. (covers FR-4)
- **AC-5**: Given per-query results, when the report is written, then the overlap thirds, their cut points, the paired paraphrase-minus-original differences and the reranker rule outcome appear for each variant and tier. (covers FR-5, FR-6)

- **AC-7**: Given a finished fixes run and a decisions file with accepted and rejected IDs, when the report is rewritten, then it has an accepted-only table per tier and variant and an unreviewed table, rejected rewrites appear in neither, and the run's measurements are unchanged. (covers FR-8)
- **AC-6**: Given the 10M tier, when the reference stage completes, then the four passage probes have results or failed cells, with their passage size, prefix and encoder cap recorded. (covers FR-7)

## 7. Failure behaviour
- **Paraphrase stage:**
  - If the fresh 40-item review rejects more than 4 rewrites, the report labels every paraphrased result provisional.
  - A rewrite the checker rejects is excluded from paraphrased scoring and counted in the report.
  - A rewrite that still contains every shared word is kept and flagged.
  - Reaching the cap stops the stage, and the questions not yet rewritten are reported as unresolved.
- **Reference stage:** a variant that fails, or exceeds the host budget, is reported as a failed cell with its reason, and the other variants keep their results. The report marks the run incomplete until every cell has a result.

## 8. Manual test
1. Run the paraphrase command from the plan into a fresh directory. Confirm the cost total, the verdict counts and the overlap drop in its report, then review the 40-item sample file and mark any rewrite that changed the meaning.
2. On the reference host, run the reference command from the plan against the RFC-0002 run directory and the paraphrase output.
3. Open the report. Check that the question IDs match the RFC-0002 run, that the overlap thirds and paired intervals appear for both question sets, and that the reranker rule outcome is stated. Then open one cited unit against its pinned source.

## 9. Out of scope
As RFC-0003 §9.

## Changes

- 2026-12-18: FR-7 dense probe; stricter FR-1 paraphrase rules
- 2026-12-18: Add the 10M dense passage-size and prefix probe (RFC-0003 §3 row 7)
- 2026-12-18: Stricter paraphrase rules and a fresh review (RFC-0003 §3 row 8)
- 2026-12-18: FR-8: decisions rest on the rewrites Hemanth accepted in review; the second review rejected 12 of 40, so the checker-passed rest is reported separately as unreviewed.
