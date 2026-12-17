---
id: 001-cpu-retrieval-pilot
rfc: RFC-0001
title: CPU-only context retrieval pilot
status: approved
created: 2026-12-17
author: karuturihemanth@gmail.com
requested_by: Hemanth
request_source: Chat request accompanying the research plan PDF
owner: Hemanth
implemented_by: [karuturihemanth@gmail.com]
support: [Hemanth]
extends: []
depends_on: []
builds_against: []
amends: []
approved_by: [karuturihemanth@gmail.com]
---

# Spec: CPU-only context retrieval pilot

## 1. Problem
This repo runs and reports the sample benchmark approved in RFC-0001 §4.

## 2. Users and context
Hemanth runs the pilot on a laptop CPU and uses its results to choose which methods merit further testing. The research plan defines the baseline, stage, and ablation questions and their original pass criteria.

## 3. User stories
- **US-1**: As the pilot owner, I want one command that produces repeatable comparisons and a readable report so I can choose which methods to test at larger scale.

## 4. Functional requirements
- **FR-1**: The local CLI must prepare public samples, run the benchmark, and save a report, structured measurements, split question IDs, and sample retrieved evidence with citations.
- **FR-2**: Use a pinned EnterpriseRAG-Bench sample as the primary benchmark. Record whether OrgForge provides both source documents and usable relevance labels. Register each dataset and model considered, its source, revision, license, and decision before use. Record a reason for exclusions or substitutions.
- **FR-3**: Construct deterministic development and test splits with approximately 20% of questions for development and 80% for test. Preserve every available gold document for those questions in each sampled tier. Choose variants on development questions and use held-out questions for the final comparison.
- **FR-4**: Compare lexical, dense, and hybrid retrieval on the same questions and tier with the same retrieval and packing budgets. Measure deduplicated document recall at 20, 50, and 100, nDCG at 10, and document recall at the 8,000-token budget. Identify questions with no gold documents separately from the recall denominator. Identify stage metrics based on proxies.
- **FR-5**: Every returned evidence unit must have a source ID, a resolvable span, and a version hash. Verify each returned citation against the corresponding source text. For the access-control check, evaluate synthetic permission groups and count every unauthorized unit returned.
- **FR-6**: Record the baseline, then vary one component at a time in the feasible stage comparisons and ablations. For every baseline, stage, and ablation named in the research plan, show its result and recommendation or the specific reason the pilot could not assess it. Include representative observed failures and distinguish pilot findings from the full protocol's gates.
- **FR-7**: Record the seed, revisions, corpus size, hardware, index size, ingestion time and throughput, query p50 and p95 latency, and CPU time. Estimate indexing cost per million corpus tokens and serving cost per thousand queries using a disclosed fixed rate card. Record the Git commit when one exists.

## 5. Non-functional requirements
- **NFR-1**: Model inference must run on the local CPU under the license and provenance guardrails in RFC-0001 §7.
- **NFR-2**: Repeating the run with the same source revisions, code, and seed must reproduce the split, corpus membership, and quality measurements. Timing and cost estimates may vary.
- **NFR-3**: Generated raw inputs and run outputs must remain local. The benchmark must not require private credentials.

## 6. Acceptance criteria
- **AC-1**: Given an initialized environment and accessible public inputs, when the CLI completes, then the selected output directory contains the report, machine-readable run data, split membership, and sample citations. (covers FR-1)
- **AC-2**: Given a candidate dataset or model, when the pilot prepares inputs, then its register records the source, revision, license, and use decision. The recorded sources include the required dataset assessment, and each selected model is used on the local CPU. (covers FR-2, NFR-1, NFR-3)
- **AC-3**: Given the same seed and pinned corpus, when inputs are prepared twice, then both runs assign the same IDs to disjoint development and test splits, and every selected question's available gold document is present in every tier. (covers FR-3, NFR-2)
- **AC-4**: Given the fixed question set and budgets, when the baseline variants run, then the report presents their results on the same cohorts with the number of scorable and unlabeled questions and the specified retrieval metrics. (covers FR-4)
- **AC-5**: Given ranked units and synthetic personas, when citations and access are checked, then each returned unit resolves to the recorded text at that version, and each result records how many units were unauthorized. A malformed citation or unauthorized unit prevents the corresponding correctness check from passing. (covers FR-5)
- **AC-6**: Given completed runs and stages blocked by the pilot limits, when the report is generated, then every planned baseline, stage, and ablation has an evidence-backed outcome or a specific blocker, and measured stage comparisons name their frozen components. (covers FR-6)
- **AC-7**: Given a scored run, when its metadata and measurements are saved, then the report and run data expose measured latency, throughput, index size and CPU time, with cost units and the rate used for conversion. (covers FR-7)

## 7. Failure behaviour
Exit visibly if the primary corpus or its relevance labels cannot be loaded. Report missing gold IDs, failed candidate runs, invalid citations, and unavailable measurements explicitly. Preserve any completed measurements and do not present an incomplete run as a passing gate.

## 8. Manual test
1. Run `uv sync --locked` and `uv run python app.py --output runs/pilot` from the repo root.
2. Open the generated report under `runs/pilot/`. Check that the results name the dataset revision, distinguish the development and test cohorts, and compare quality, latency, and cost for the baseline variants. Every skipped stage must give a reason.
3. Follow a sample citation in the run output to the pinned source. Confirm the recorded span matches the text and the version is the one used by the run. Check the report's citation and access-control counts.

## 9. Out of scope
As RFC-0001 §9.
