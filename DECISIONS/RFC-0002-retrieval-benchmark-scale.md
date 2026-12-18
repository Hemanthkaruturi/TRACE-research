---
id: RFC-0002
title: Context retrieval benchmark at scale
status: approved
classification: internal
signoffs_required: 1
approvers: [Hemanth]
requested_by: Hemanth
request_source: Feedback on the CPU-only retrieval pilot and follow-up scope confirmation
owner: Hemanth
supersedes: []
related_rfcs: [RFC-0001]
author: karuturihemanth@gmail.com
created: 2026-12-17
approved_by: [karuturihemanth@gmail.com]
---

# RFC-0002 — Context retrieval benchmark at scale

## 1. Summary
Extend the laptop pilot with a comparison of BM25 and a small-model routing-card hierarchy at 10M tokens, 20M tokens, and full EnterpriseRAG-Bench scale. Start diagnostics on the laptop. Use reference hosts supplied by Hemanth for final performance measurements and the teacher reference.

## 2. The need
**User scenario:** Hemanth needs to decide whether the hierarchy merits further development. The pilot measured a clustering baseline and found strong BM25 recall at smaller tiers. It measured BM25 alone on the 10M-token tier.

**Done means:** Matched results show where the routing-card hierarchy and individual components improve or degrade retrieval quality, latency, and cost. The report includes uncertainty and a recommendation grounded in the larger-scale comparisons.

## 3. Interview record
| # | Question | Answer | Effect |
| --- | --- | --- | --- |
| 1 | Where should the follow-up run? | Begin on the laptop. Use supplied reference CPU and GPU hosts for the final comparison and teacher run. | Confirmed |
| 2 | How should it relate to the pilot? | Extend the pilot. Preserve its artifacts and use them for comparison. | Confirmed |
| 3 | How should the teacher run without a supplied GPU? | Through OpenRouter with Hemanth's API key, capped at US$10 for the teacher stage. Larger models are welcome because the teacher serves only this evaluation, not the product. | Confirmed 2026-12-17; amends §4, §7 and §9 |

### Read-back
- **Confirmed:** Hemanth requested a matched scale comparison, stronger licensed embeddings, reranker profiling, additive routing cards with LambdaMART navigation, a teacher reference, larger OrgForge coverage, confidence intervals, and Git revision tracking.
- **Tensions:** The laptop has no GPU. The reference results depend on access to the supplied hosts.
- **Open decisions:** None for the laptop phase. Host access and capacity are prerequisites for the reference phase.
- **Docs to update after approval:** Update the architecture and run commands when the follow-up benchmark is implemented.

## 4. Proposal
- Account for all 500 EnterpriseRAG-Bench questions. Keep the 100 questions used in the pilot available for development and historical comparison. Use the 400 previously unused questions as the primary holdout. Split results by question type and evidence count, and describe the questions without document labels separately.
- At 10M, 20M and the full corpus, compare BM25, dense retrieval, hybrid retrieval, reranking, the original clustering baseline, and the routing-card hierarchy. Compare on matched questions, citation rules, and budgets. Keep the original evidence units searchable when adding cards that contain fields, gists, and resolved entities. Compare heuristic and LambdaMART navigation and measure ablations that remove cards, gists, or entity resolution.
- Compare stronger licensed embeddings with the original dense model. Investigate Granite and Qwen3-Embedding-0.6B. Profile the reranker on fixed candidate sets, separating tokenization, padding, and inference time. Re-measure top-50 latency and ranking quality before making a retention decision.
- Test parsing on raw files. Evaluate date extraction and GLiNER2 against usable field annotations and test entity resolution with labeled aliases beyond capitalization. Generate several hundred OrgForge questions with independently checkable evidence labels. Report the denominator and bootstrap confidence intervals, including paired intervals for differences between methods.
- Run an offline teacher on a fixed, stratified panel of held-out questions. Run a teacher set through OpenRouter, with a pinned provider per model and one US$10 spending cap for the whole teacher stage. The set is DeepSeek-V4-Pro and DeepSeek-V4-Flash (MIT), and Qwen3.5-397B-A17B and Qwen3.5-35B-A3B (Apache-2.0). Run them in that order, so the largest teacher is measured first if the cap is reached. Teacher outputs are evaluation references only and are never used to train or tune a product stage. The license gate checks each model at its pinned revision before use. Kimi K3 is excluded pending review of its custom license. At current list prices the full set costs about US$3 on the planned panel. Amended 2026-12-18: the teacher question is whether a strong open-weight LLM ranks BM25's candidates better than BM25 does. The teacher runs on every labelled 10M holdout question kept by the baseline run (375). Each question's candidates are BM25's top 24 documents, each shown by its best passage. Results are paired against BM25's order of the same documents. At current list prices this costs about US$4 for all four models. Record the provider, quantization and model identifiers that OpenRouter reports, and label the results as a hosted reference whose weights were not verified. Keep the supplied-GPU path as an option that verifies the weights hash. Record Git commits, exact model and dataset revisions, hardware, and resource use for every benchmark stage.

## 5. Alternatives considered
- Extending the small-tier comparison would resolve implementation questions while leaving scale and the intended hierarchy unevaluated.
- Waiting for reference hosts before starting would delay diagnostics that the laptop can run.
- Starting an independent benchmark would lose direct continuity with the pilot's citations, baselines, and artifacts.

## 6. Risks and objections
- The pilot scored 74 labeled test questions, including 14 with multiple labeled documents. The release contains 470 with document labels. The original 100-question sample has been seen, so the follow-up needs a fresh holdout.
- The pilot's date regex matched 2 of 200 metadata dates. Recognizing dates within timestamps raised that to 8 in the same sample. Date coverage and extraction quality need separate measures.
- The reranker already batches pairs. The recorded latency alone does not identify the bottleneck. Keep score-preserving changes and quality-changing settings separate during profiling.
- At full scale, encoding and indexing can exceed the laptop's practical capacity. Record reference host resources and distinguish laptop measurements from reference-host measurements.
- Keep HERB out of the follow-up pending counsel's assessment of the intended use. IBM explicitly lists the original Granite embedding family under Apache 2.0. Review this publisher evidence against the exact model revision before admitting Granite. [Creative Commons guidance](https://creativecommons.org/faq/#does-my-use-violate-the-noncommercial-clause-of-the-licenses) · [IBM Granite Embedding release documentation](https://github.com/ibm-granite/granite-embedding-models/blob/main/README_r1.md)

## 7. Impact
**Repos touched:** `memondemand`. This extends the CPU-only retrieval pilot in `specs/001-cpu-retrieval-pilot`. The pilot artifacts remain the baseline record.

**Constitution check:** The laptop phase uses local CPU inference. Final retrieval serving is measured on a reference CPU. The follow-up teacher is an offline reference, not part of the serving path. It runs through OpenRouter. The prompts contain only public benchmark text. All model revisions must meet the license guardrail. Every returned evidence unit carries source ID, span and version hash, with citation and permission checks repeated at scale.

**Cost / performance / security notes:** Report observed runtime, memory, index size, and the cost method. Use only supplied reference hosts. Paid provisioning requires separate authorization. Run model stages other than the teacher through locally controlled inference. The teacher stage stops before any request whose worst-case cost would exceed US$10 in total. Read the OpenRouter key only from the environment. Never log or store it.

## 8. Cross-repo contract (only if classification is `api`)
N/A, internal.

## 9. Out of scope
Production deployment, hosted model inference other than the OpenRouter teacher reference, paid hardware procurement, and HERB use without a favorable licensing review.

## 10. Open questions
_None for starting the laptop phase. Reference host access is required before its measurements can run._

## Changes

- 2026-12-17: Teacher runs on OpenRouter under a US$10 cap with a larger licensed model set
- 2026-12-18: The teacher reranks BM25's top 24 documents on all 375 labelled 10M holdout questions, paired against BM25 (Hemanth)
- 2026-12-18: Decided from the 10M and 20M results: the routing-card line is closed and dense-only retrieval is dropped. BM25 is the default and hybrid with granite is the only remaining candidate. The rerank rows rerank whichever hybrid scored higher on development questions (bge-micro at 10M, granite at 20M), so they are not comparable across tiers (Hemanth)
