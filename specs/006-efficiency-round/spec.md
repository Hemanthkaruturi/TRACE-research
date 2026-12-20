---
id: 006-efficiency-round
rfc: RFC-0007
title: Efficiency round for the cross-domain default
status: approved
created: 2026-12-20
author: Claude Opus 5.5, drafted for Hemanth
requested_by: Hemanth
owner: Hemanth
implemented_by: []
support: []
extends: []
depends_on: [005-cross-domain-confirmation]
builds_against: []
amends: [005-cross-domain-confirmation]
approved_by: [karuturihemanth@gmail.com]
---

# Spec: Efficiency round for the cross-domain default

## 1. Problem
This repo's share of RFC-0007. The overnight confirmation run kept BM25 as the default on two efficiency limits that NQ set:
- S8 and S8t's p95 was 391 ms, over 300 ms;
- indexing cost $0.053 per 1M tokens, over $0.05.

Both come from implementation overhead. This round removes that overhead with two changes, proves the outputs unchanged, re-measures against the unchanged limits, and closes the rule-3 gap with a seventh system, S7.

## 2. Users and context
Hemanth reads the round's report to see whether the frozen decision rule, with rule 3 amended, now names a TRACE default. Every accuracy result comes from the RFC-0006 runs (`runs/c3-scores`) unless an equivalence check fails in a domain. The frozen question sets, labels, alias sheets and G1 results are reused as they are.

## 3. User stories
- **US-1**: As Hemanth, I want the speed and cost fixes proven not to change any retrieved context, so the accuracy results carry over without re-scoring.
- **US-2**: As Hemanth, I want cost and latency re-measured on the same hosts and limits, so the verdict is comparable with RFC-0006's.
- **US-3**: As Hemanth, I want the rule to name a candidate when title context is dropped, so the decision has no gap.

## 4. Functional requirements
- **FR-1**: Alias expansion. The alias graph builds its expansion name list (every global, unambiguous alias) once, when the graph is built. `expand` gives the same text as before for every query.
- **FR-2**: Encoder batching. Documents are embedded in batches filled up to a token budget, with units grouped by token length. Vectors are returned in the input order. The 272-token cap, pooling, weights, precision and the query path are unchanged.
- **FR-3**: Equivalence checks, as a run phase, per domain:
  1. the expansion of every frozen question (original, paraphrase and blind) is identical before and after FR-1;
  2. on a seeded 10K-unit sample (every unit where a domain has fewer), vectors from the FR-2 encoder match the T013 vectors at cosine ≥ 0.9999;
  3. each of the six systems' 8K context sets is identical to its RFC-0006 run on at least 99% of questions.

  The phase writes one record per domain with each check's result. A domain that fails any check is marked for re-scoring.
- **FR-4**: Re-scoring. A domain marked by FR-3 is scored again on the c3 with the new code, every wording RFC-0006 scored, and its new scores replace the RFC-0006 ones in the report.
- **FR-5**: Indexing cost. A fresh L4 run embeds NQ and ERB 10M from scratch with the FR-2 encoder. Cost per 1M tokens uses the same token count and the recorded L4 price ($0.736/h) as RFC-0006. ERB 20M is not used for cost, as its RFC-0006 run reused ERB 10M's vectors.
- **FR-6**: Latency. Every scored domain is run on the c3, all systems, the same question sets, one run at a time. p95 for queries up to 64 tokens is judged against 300 ms; ≤32, 33–128 and >128 tokens are reported.
- **FR-7**: S7. A seventh system: the hybrid of BM25 and Qwen3-Embedding-0.6B at 384 dimensions with reciprocal rank fusion, over the units without title context (S1's units), with no alias graph. It runs on every domain on the same frozen question sets and labels; the report carries RFC-0007 §4's note that these sets were seen before.
- **FR-8**: Decision rule. RFC-0006 §4 stands, with rule 3 as amended in RFC-0007 §4: when titles are dropped, the candidate is S8 in place of S8t and S7 in place of S7t, and rule 1 applies to it with its own latency and cost.
- **FR-9**: Report. The round's report gives, in order: the answer under the amended rule; the equivalence checks per domain; indexing cost for NQ and ERB 10M, old and new; latency per domain and band, old and new; S7 against S1 per domain and wording; and any domain re-scored.

## 5. Non-functional requirements
- **NFR-1**: Queries run on the c3 CPU host and document embedding on one L4 GPU, as in spec 005.
- **NFR-2**: No change to models, units, title context, alias rules, question sets, labels or limits. Only FR-1, FR-2, FR-7 and FR-8 change code behaviour.
- **NFR-3**: Every run records its host, code commit, weights and environment. The freeze is moved before any FR-3 check or measurement.
- **NFR-4**: Every VM gets a self-delete timer of at most 3 h and is deleted when its work is copied back with verified hashes.

## 6. Acceptance criteria
- **AC-1**: Given the frozen questions of a domain, when they are expanded with the graph built once and with the per-query build, then every expansion is identical. (FR-1, FR-3)
- **AC-2**: Given units of mixed lengths in a known order, when they are embedded with the FR-2 batching, then the vectors come back in input order and match one-at-a-time embedding at cosine ≥ 0.9999. (FR-2)
- **AC-3**: Given a token budget, every batch holds at most that many tokens, except one unit longer than the budget, which forms its own batch. (FR-2)
- **AC-4**: Given a domain whose context sets differ on more than 1% of questions, the FR-3 record marks it for re-scoring and the report lists it. (FR-3, FR-4)
- **AC-5**: Given rows where S1t loses clearly to S1 and rule 2 selects S7t, the decision names S7 as the candidate and applies rule 1 to S7. (FR-8)
- **AC-6**: Given rows where titles are kept, the decision is the same as RFC-0006's rule on the same rows. (FR-8)

## 7. Failure behaviour
A failed equivalence check never stops the round. It marks the domain for re-scoring (FR-4). A host run that fails is retried once, then skipped and reported. If the fresh L4 cost is still over $0.05, rule 1 fails as written; no limit changes.

## 8. Manual test
1. `uv run pytest` passes, including AC-1 to AC-6.
2. Run the FR-3 phase on SciFact on the laptop CPU and read its record.
3. Embed 1,000 NQ units with the old and new batching on CPU and compare their vectors and time.

## 9. Out of scope
- The approximate vector index.
- Any change listed in NFR-2.
- Finishing the Wikinews and SEC labelling. RFC-0007 §10 leaves it open; it is decided separately.

## Changes
- 2026-12-20: Drafted from RFC-0007.
