---
id: RFC-0007
title: Efficiency round for the cross-domain default
status: approved
classification: internal
signoffs_required: 1
approvers: [Hemanth]
requested_by: Hemanth
request_source: Hemanth's decisions on the overnight cross-domain report (2026-12-20)
owner: Hemanth
supersedes: []
related_rfcs: [RFC-0006]
author: Claude Opus 5.5, drafted for Hemanth
created: 2026-12-20
approved_by: [karuturihemanth@gmail.com]
---

# RFC-0007 — Efficiency round for the cross-domain default

## 1. Summary
The overnight confirmation run (RFC-0006, `runs/cross-domain/REPORT.md`) kept BM25 as the default. Neither TRACE candidate lost clearly to BM25 anywhere. They failed on two efficiency limits, both set by NQ:
- S8t's p95 for queries up to 64 tokens was 391 ms, over 300 ms.
- Indexing cost $0.053 per 1M tokens, over $0.05, and this was the only condition S7t failed.

The causes are known. S8's query expansion rebuilds the whole alias name list on every query (NQ has 8,065 aliases; S7t over the same 202,789 units runs at 145 ms). The encoder pads each batch of 64 units to its longest, unsorted, so 59.3% of the positions it computed on NQ were padding (21.8% on ERB 10M). The L4 computed positions at the same rate in both domains, so padding explains the whole cost gap.

This round makes exactly two changes:
- **(a)** build the alias name list once at index time;
- **(b)** token-budget, length-bucketed batching in the encoder.

It proves with equivalence checks that accuracy is unchanged, so the RFC-0006 accuracy results carry over without re-scoring. It then re-measures indexing cost and latency against the unchanged limits. It also closes a gap in decision rule 3 and adds S7 (the hybrid without titles) as a measured system.

## 2. The need
- The rule failed TRACE on speed and cost, not accuracy. Both failures come from implementation overhead, not from the method.
- A model, a threshold or a decision rule that changed after seeing the results would be tuning. This round changes only how the same outputs are computed, checks that they are the same, and keeps every limit.
- Rule 3 drops titles, but rule 2's fallback (S7t) has titles by definition. The rule does not say what ships then.

## 3. Interview record
| # | Question | Answer | Status |
| --- | --- | --- | --- |
| 1 | Which changes? | (a) the alias name list built once at index time; (b) token-budget, length-bucketed batching in the encoder. No other changes. | Confirmed (Hemanth, 2026-12-20) |
| 2 | Do the limits change? | No: $0.05 per 1M indexed tokens and p95 300 ms for queries up to 64 tokens on the c3. | Confirmed (Hemanth, 2026-12-20) |
| 3 | How does accuracy carry over? | By equivalence checks, without re-scoring. A domain that fails any check is re-scored. | Confirmed (Hemanth, 2026-12-20) |
| 4 | What is re-measured? | Indexing cost for NQ and ERB 10M in a fresh L4 run (not ERB 20M, which reused ERB 10M's vectors). Latency on the c3 for every domain. | Confirmed (Hemanth, 2026-12-20) |
| 5 | How is the rule-3 gap closed? | When rule 3 drops titles, the candidate is the title-free version of whatever rule 2 selects. S7 (hybrid, no titles) is added as a measured system on the same frozen sets, noting that these sets have been seen before. | Confirmed (Hemanth, 2026-12-20) |
| 6 | Wikinews and SEC labelling? | Optional in the same round. | Open (§10) |

## 4. Proposal
- **Change (a), alias expansion.** `AliasGraph.expand` builds its name list (every global, unambiguous alias) once, when the graph is built, not per query. The expansion of every query must be identical.
- **Change (b), encoder batching.** Units are grouped by length, and each batch is filled up to a token budget instead of a fixed count of units. Vectors are written back in the original unit order. The 272-token cap, pooling, weights and precision are unchanged.
- **Equivalence checks, run before any new measurement.** A domain passes only if all three hold:
  1. alias expansions are identical for every frozen question (original, paraphrase and blind);
  2. vectors from the new encoder match T013's at cosine ≥ 0.9999 on a seeded 10K-unit sample per domain (every unit where a domain has fewer);
  3. the 8K context sets of all six systems are identical to RFC-0006's on at least 99% of questions.

  If any check fails in a domain, that domain is re-scored on the c3 with the new code, all wordings, and its new scores replace the RFC-0006 ones.
- **Re-measurement.**
  - Indexing cost: a fresh L4 run, embedding NQ and ERB 10M from scratch with the new batching. The cost per 1M tokens uses the same tokens counted and the same recorded L4 price ($0.736/h).
  - Latency: every domain on the c3, all systems, the same query sets, the same bands (up to 64 tokens for the limit; ≤32, 33–128, >128 reported).
- **S7.** The hybrid of BM25 and Qwen3-Embedding-0.6B with reciprocal rank fusion, over the units without title context (S1's units). It runs on the same frozen question sets and labels as the other systems. The report states that these sets were scored before and their results seen.
- **Decision rule.** RFC-0006 §4 stands, with rule 3 amended: *Title context stays only if S1t shows no clear loss against S1 and S8t shows no clear loss against S8, in every domain. Otherwise the candidate is the title-free version of whatever rule 2 selects: S8 for S8t, S7 for S7t. Rule 1's conditions apply to that candidate.*
- **Order.** Change (a) and its check 1, then change (b) and checks 2 and 3, then the freeze move, then the L4 and c3 runs, then the rule and the report.

## 5. Alternatives considered
- **An approximate vector index.** Not needed for this round: S7t's exact search stays at 144–182 ms from 4K to 203K units. It could be pre-registered later if corpora grow well past NQ's size.
- **Raising either limit.** Rejected: that would be tuning after seeing results.
- **Shorter units for NQ.** Rejected: it changes the evidence and so the accuracy results.

## 6. Risks and objections
- **Vector drift from batching.** Padding is masked, so vectors should not change, but floating-point order can. Check 2 catches it.
- **Seen sets.** S7 is scored on sets whose results for the other systems are already known. The report says so, and S7 decides nothing until a candidate needs it under amended rule 3.
- **Cost may still fail.** Without padding, the measured rate suggests about $0.022 per 1M tokens for NQ. That is an estimate; if the fresh run stays over $0.05, the rule fails as written.
- **The cost denominator uses another tokenizer.** Tokens are counted with the RFC-0002 encoder's tokenizer on units without titles (NQ 20.0M), while Qwen encodes 22.2M with titles. The metric is unchanged here, as frozen, and the report states both.

## 7. Impact
- **Code:** `core/retrieval/aliases.py` (expansion built once), `connectors/search/scale_models.py` (batching), the S7 system in `connectors/search/domain_runner.py`, and the decision rule in `core/retrieval/confirmation.py`. Tests for each, and the equivalence checks as a run phase.
- **Padding, measured on CPU (2026-12-20):** NQ 59.3% and ERB 10M 21.8% of computed positions; length sorting leaves 0.0–0.1% (`runs/cross-domain/padding-nq.md`).
- **Cost:** one L4 session (about 3 h, under $5), one c3 session (about 2 h, under $3).
- **Spec:** spec 005 gains the amended rule 3, S7, and the equivalence checks, or a new spec 006 holds them.

## 8. Cross-repo contract (only if classification is `api`)
None.

## 9. Out of scope
- Any change to models, units, title context, the alias rules or the limits.
- The approximate vector index.
- The real-document pilot.

## 10. Open questions
1. Finish the Wikinews and SEC labelling in this round? It costs about 70 Opus sessions on the Claude plan; the long news and legal passages made each session costly overnight. Without it, neither domain is scored.

## Changes
- 2026-12-20: Drafted from Hemanth's decisions on the overnight report.
