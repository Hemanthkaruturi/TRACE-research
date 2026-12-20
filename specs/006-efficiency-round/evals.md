---
id: 006-efficiency-round
spec: spec.md
spec_version: 7e73b254a29c3ac4154c24f7a04d696c618495e6b8608bd18b9798f5f7200315
status: not-run
created: 2026-12-20
---

# Evaluations: Efficiency round for the cross-domain default

| ID | Scenario | Input | Expected | Covers | How checked |
| --- | --- | --- | --- | --- | --- |
| E1 | Expansion built once | a graph from hand-made documents with global, local, ambiguous and lineage aliases; 20 queries naming them | `expand` equals the per-query reference on every query; the name list is built once across 20 calls | AC-1 | pytest |
| E2 | Batching keeps order and vectors | 50 texts of lengths 1–300 tokens in shuffled order, stub encoder | vectors in input order; cosine ≥ 0.9999 against one-at-a-time embedding | AC-2 | pytest |
| E3 | Token budget | the E2 texts and a budget of 512 tokens, one text over 512 | every batch holds at most 512 tokens except the long text alone | AC-3 | pytest |
| E4 | S7 runs | the spec 005 30-document fixture | S7 is present for every question, over S1's units, with no title in its index text and no alias expansion | FR-7 | pytest |
| E5 | Titles dropped, rule 2 picks S7t | fixed rows: S1t loses clearly to S1 in one domain; S8t loses clearly to S7t in one domain | the decision names S7 and applies rule 1 to S7's average, p95 and cost | AC-5 | pytest |
| E6 | Titles kept | the fixed rows of spec 005's decision tests | the same decision as RFC-0006's rule | AC-6 | pytest |
| E7 | Checks mark re-scoring | rankings differing on 2 of 100 questions; vectors with one pair at cosine 0.9990 | the record fails checks 2 and 3 and marks the domain for re-scoring | AC-4 | pytest |
| E8 | Report order | fixed records for two domains, one re-scored | FR-9's sections in order; the re-scored domain listed | FR-9 | pytest |
| E9 | Check 1 on real graphs | every scored domain's frozen questions | a record per domain with identical expansions or a re-scoring mark | FR-3 | run record |
| E10 | Check 2 on real vectors | a seeded 10K-unit sample per scored domain on the L4 | a record per domain with the minimum cosine | FR-3 | run record |
| E11 | Fresh cost | NQ and ERB 10M embedded from scratch on the L4 | cost per 1M tokens recorded for each, against $0.05 | FR-5 | run record |
| E12 | Latency and S7 | every scored domain on the c3, all wordings | p95 per band for seven systems; S7 scored | FR-6, FR-7 | run record |
| E13 | Check 3 | E12's rankings against the RFC-0006 rankings (hashes from the manifest) | a record per domain with the share identical, re-scoring marked below 99% | FR-3, FR-4 | run record |

## Scenario catalogue (things real users will do that nobody wrote down)
- A domain where no local alias changes any unit: S7's vectors are all reused from S8's.
- A query that names no alias: expansion returns the query unchanged, before and after.
- A corpus of units that are all the same length: bucketing changes nothing and the vectors are bit-identical.
- An RFC-0006 ranking file moved or altered outside git: check 3 fails and the domain is re-scored.
