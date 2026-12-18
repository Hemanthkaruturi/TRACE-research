---
id: 002-retrieval-benchmark-scale
rfc: RFC-0002
title: Context retrieval benchmark at scale
status: approved
created: 2026-12-17
author: karuturihemanth@gmail.com
requested_by: Hemanth
request_source: Feedback on the CPU-only retrieval pilot and follow-up scope confirmation
owner: Hemanth
implemented_by: []
support: []
extends: [001-cpu-retrieval-pilot]
depends_on: []
builds_against: []
amends: []
approved_by: [karuturihemanth@gmail.com]
---

# Spec: Context retrieval benchmark at scale

## 1. Problem
This extension measures the routing-card approach under the larger-scale conditions specified in RFC-0002 §4. It adds benchmark phases and diagnostics to the existing pilot.

## 2. Users and context
Hemanth uses the laptop for development diagnostics and supplies the reference CPU and GPU hosts for the final measurements. The original pilot is the historical comparison. Retrieval quality, latency and cost are measured per variant and per hardware setting.

## 3. User stories
- **US-1**: As the benchmark owner, I want matched comparisons at scale with a fresh holdout and a teacher reference so I can decide whether to invest in the routing-card hierarchy.
- **US-2**: As the benchmark owner, I want profiles and component ablations so I can see which changes improve the result and what each costs.

## 4. Functional requirements
- **FR-1**: Provide distinct laptop diagnostics and reference benchmark modes. Preserve the pilot artifacts and generate a separate report, machine-readable results, cohort membership, and evidence audit per follow-up run. Distinguish laptop measurements, reference measurements, and unavailable stages.
- **FR-2**: Account for all 500 questions in the pinned EnterpriseRAG-Bench release. Use the 100 previously exposed questions for development and historical comparison and reserve the other 400 for the primary holdout. Report results by question type and number of labeled evidence documents. Report questions without document labels separately from evidence recall, with explicit counts for questions, mapped evidence, and any unresolved source IDs.
- **FR-3**: Compare BM25, the pilot and stronger licensed dense encoders, hybrid search, reranking, the original clustering baseline, and the full routing-card hierarchy at nested 10M and 20M token targets and full corpus scale. Preserve labeled documents in each tier and use matched corpus membership, question IDs, evidence budgets and scoring. Include the pilot's retrieval metrics, evidence precision at 10, query latency, indexing cost, serving cost, and citation and access-control audits.
- **FR-4**: Keep the original evidence units searchable. Add routing cards with extracted fields, small-model gists, and resolved entities. Route through the resulting hierarchy with both heuristic and LambdaMART navigation. Compare matched ablations for cards, gists, and entity resolution. Resolve promoted evidence to its original source span and version, and enforce access control on the evidence returned through both paths.
- **FR-5**: Verify release terms before model use. Evaluate Granite and Qwen3-Embedding-0.6B as stronger embedding candidates. Profile top-50 reranking on identical candidate lists, recording tokenization, padding, and inference time separately, including input lengths and execution settings. Re-measure ranking quality after changes and report whether the measured gain reaches three percentage points of nDCG at 10 with less than 60 ms added p95 CPU latency.
- **FR-6**: Measure parser coverage, failures and citation fidelity on representative raw inputs. Evaluate date extraction and GLiNER2 field extraction on annotated examples. Report date accuracy for dates present in the body separately from agreement with record metadata. Evaluate entity resolution with labeled aliases that differ beyond letter case. Generate at least 300 OrgForge questions with independently checkable evidence labels and report label coverage.
- **FR-7**: Run an offline teacher comparison on every labelled 10M holdout question kept by the baseline run. Each question's candidate pool is BM25's top 24 documents, each shown by its best passage, and the teacher is compared with BM25's order of the same pool. The record pins each teacher's model, revision, OpenRouter route and provider, and the provider and quantization OpenRouter reports. Evaluate the named candidate in RFC-0002 §4 after license verification, through OpenRouter under a US$10 cap or on a supplied GPU after checkpoint verification. Compare the teacher and tested retrieval methods on the same panel and record the teacher's limits.
- **FR-8**: Report denominators and 95% confidence intervals for comparative quality and measured latency, with paired bootstrap intervals for differences on matched queries. Record exact Git commits, dataset and model revisions, seeds, hardware, and resource use for each scored run.

## 5. Non-functional requirements
- **NFR-1**: Keep diagnostics and serving inference on the CPU. Run the offline teacher through OpenRouter, or on supplied self-managed GPU hardware. Cap the OpenRouter teacher stage at US$10. Apply the license and provenance guardrails in RFC-0002 §7.
- **NFR-2**: Keep the primary holdout out of model and settings selection. Make cohort membership and uncertainty estimates reproducible from their saved inputs and seeds.
- **NFR-3**: Use a fresh output directory for each run. Preserve completed measurements when a later stage fails.

## 6. Acceptance criteria
- **AC-1**: Given the pilot's run artifacts and a fresh output path, when a laptop diagnostic completes, then a separate report identifies measured diagnostics and pending reference stages. (covers FR-1, NFR-3)
- **AC-2**: Given the pinned question table and original split, when cohorts are generated, then all 500 IDs appear exactly once in the partition of 100 exposed and 400 unseen IDs. The report separately counts question types, unlabeled questions, and unresolved evidence IDs. (covers FR-2, NFR-2)
- **AC-3**: Given the supplied reference CPU and pinned corpus, when the matched suite completes, then every required comparison has results at each of the three tiers or an explicit failed gate. A membership check verifies the nested tiers and gold evidence and a run audit verifies the common questions and budgets. (covers FR-3)
- **AC-4**: Given a cited unit and a card referencing it, when flat and hierarchical paths return evidence and ablations toggle cards, gists or entity resolution, then the original unit stays indexed and any returned reference verifies against that unit's source. The audit rejects unauthorized evidence and distinguishes heuristic and learned navigation. (covers FR-4)
- **AC-5**: Given the same 50 candidates per query, when CPU reranker configurations are profiled, then the report shows timing components, ranking scores and threshold outcomes for the original and selected configuration. Selected models have pinned license evidence. (covers FR-5, NFR-1)
- **AC-6**: Given raw files, labeled dates and entities, and generated OrgForge questions, when diagnostics complete, then the report includes parser and citation results by format, separate body and metadata date scores, alias results, and the generated question and label counts. (covers FR-6)
- **AC-7**: Given a licensed teacher reached through OpenRouter or a verified local checkpoint, when the offline panel finishes, then panel IDs, the paired teacher-minus-BM25 differences on the same pools, the pinned revisions, reference settings, the reported provider and model, the cumulative cost, and the teacher comparisons appear in the result. Requests stop before the US$10 cap would be exceeded. (covers FR-7, NFR-1)
- **AC-8**: Given repeated reports on the same pinned data and build, when measurements are compared, then cohort membership and seeded intervals agree for identical inputs. Each result identifies its denominator, Git commit, source revisions and hardware. (covers FR-8, NFR-2)

## 7. Failure behaviour
Report invalid citations and access violations as failed checks. When the next teacher request could exceed the cap, stop the stage and mark the remaining panel entries unresolved. Record missing evidence IDs, license decisions, unavailable hosts, failed runs, and unmeasured cells. Preserve completed measurements. Report the final benchmark as incomplete until required reference measurements are available.

## 8. Manual test
1. Run `uv sync --locked` and `uv run python app.py --benchmark scale --phase laptop --output runs/scale-laptop` from the repo root.
2. Open the report in `runs/scale-laptop/`. Verify the 100 and 400 question cohorts, review date and reranker diagnostics, and open one citation against its pinned source.
3. On the supplied reference hosts, run the reference phase using the commands in the implementation plan. Check the 10M, 20M and full-corpus rows for the same holdout IDs and budgets. Check the offline teacher panel, paired intervals, source versions, and permission counts. For the OpenRouter teacher, confirm the recorded provider, model and cost total, and that the total stays at or below US$10.

## 9. Out of scope
As RFC-0002 §9.

## Changes

- 2026-12-17: Teacher runs on OpenRouter under a US$10 cap with a larger licensed model set
- 2026-12-18: FR-7: the teacher reranks BM25's top 24 documents on all 375 labelled 10M holdout questions, paired against BM25 (RFC-0002 amendment)
