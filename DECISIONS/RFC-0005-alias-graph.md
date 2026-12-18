---
id: RFC-0005
title: Alias graph built at ingestion
status: superseded
classification: internal
signoffs_required: 1
approvers: [Hemanth]
requested_by: Hemanth
request_source: Hemanth's review of the Aster 7 results, 2026-12-18 ("codename expansion is our strongest result")
owner: Hemanth
supersedes: []
related_rfcs: [RFC-0003, RFC-0004]
author: karuturihemanth@gmail.com
created: 2026-12-18
---

# RFC-0005 — Alias graph built at ingestion

## 1. Summary
Generalise RFC-0004's codename expansion (S6) into an alias graph built when documents are read. The graph maps each name a product goes by to the product it refers to:
- codenames
- model names
- SKUs
- common shorthand

At query time, BM25 expands the query with the aliases of every product it names, as S6 does now. The graph is measured on both tracks against BM25 and S6, with paired intervals. Wrong-product contamination is a first-class result, because a bad edge pulls in the wrong product.

## 2. The need
**User scenario:** Product teams ask about a product by one name while documents use another: "Aster 7 Pro Max" in the question, "K3" in the spec sheet, "Kestrel" in an engineering status report. Codename expansion was the only Aster 7 system that beat BM25 with an interval that excludes zero. In the haystack dry run it raised "all values found" from 64.7 to 88.2 (+23.5 [5.9, 47.1]), and on the spec-sheet CSV it found 83% of evidence against BM25's 58%. It only knows codenames stated in one sentence pattern.

**Done means:** A report showing, for each track and wording:
- the alias graph against BM25 and against S6, as paired differences with intervals
- contamination
- the graph's size by alias kind
- precision of the edges, checked against the hand-written dictionary and a sample Hemanth reviews

## 3. Interview record
| # | Question | Answer | Effect |
| --- | --- | --- | --- |
| 1 | Which alias kinds? | Codenames, model names, SKUs and common shorthand, all mapped to products. | Confirmed (Hemanth, 2026-12-18) |
| 2 | Where is it measured? | On both tracks: Aster 7 and EnterpriseRAG-Bench. | Confirmed (Hemanth, 2026-12-18) |
| 3 | Does today's data contain those alias kinds? | Measured 2026-12-18. Aster 7 v2.1 has codenames (K0–K3: 382 mentions; Kestrel; Heron) and almost nothing else. Its SKU-like strings are claim and ticket IDs such as PWR-001, and shorthand like "PM" appears once. The current parser finds no codename statements in the EnterpriseRAG-Bench 10M tier. | Tension: see §10 |
| 4 | Built by rules or by a model? | Not asked yet. | Open decision |

### Read-back
- **Confirmed:** rows 1–2.
- **Tensions:** neither track yet contains SKUs or shorthand, so most of the graph cannot be measured on today's data (row 3).
- **Open decisions:** §10.
- **Docs to update after approval:** ARCHITECTURE.md (ingest builds the graph), CODEMAP.md, the method document's S6 description.

## 4. Proposal
- **Built at ingestion, on the CPU, with no hosted model.** It is read from:
  - explicit statements ("Aster 7 Pro Max (codename K3)", "SKU A7PM-256-BLK is the Aster 7 Pro Max")
  - table columns that a header or neighbouring statement ties to a product
  - repeated co-mention patterns, kept only when no other product competes for the alias
- **Each edge keeps:** its kind, the file and span that state it, and a confidence.
- **Ambiguous aliases are not expanded.** An alias that maps to more than one product, such as "Pro" (Aster 7 Pro or Aster 6 Pro), is left out of expansion and listed in the report.
- **Product lineage stays separate from aliases.** "Aster 6" is the previous generation, not an alias of "Aster 7". Lineage edges are kept but never used for expansion, because doing so would pull in exactly the trap files that contamination measures.
- **Query time:** S8, BM25 with alias expansion from the graph, sits beside S6, with the hand-written dictionary as the upper-bound control.
- **Measurement:**
  - Aster 7 v2.1 in both modes and both wordings.
  - EnterpriseRAG-Bench 10M on the original wording and on the paraphrases Hemanth accepted in review.
  - On each: paired differences against S1 and S6, contamination, and edge precision.

## 5. Alternatives considered
- **Keep S6 as is.** It is the best result so far, but it handles one alias kind and one sentence shape.
- **Ask an LLM to list aliases per document.** That would likely find more, but it adds a hosted or GPU model to ingestion. It can be compared later as a teacher for the rules, as RFC-0002 did for ranking.
- **Dense retrieval instead of aliases.** Hybrid models don't connect "K3" to "Aster 7 Pro Max" in these runs: S2 and S4 trail S6 on all values found.

## 6. Risks and objections
- **Wrong edges cause contamination.** One bad edge can pull a whole wrong product into the budget. Ambiguous aliases are excluded and lineage is not expanded. Contamination is reported against S1 and S6.
- **Little to measure today.** Without SKUs or shorthand in either corpus, the generalisation can't show a gain beyond S6, which is §10's question 1.
- **Small package.** Aster 7 has 59 questions, so only large effects such as S6's +23.5 will clear zero.

## 7. Impact
**Repos touched:** `memondemand`. A graph builder at ingest, S8, and report sections on both tracks.

**Constitution check:**
- CPU only, and no hosted model at ingest or query time.
- Every edge keeps its source file and span, so expansions can be traced.
- No question or gold evidence is used to build the graph.

**Cost / performance / security notes:**
- Ingest cost is a single pass over the text.
- Query cost is S6's, about 1 ms at p95.
- EnterpriseRAG-Bench 10M runs on the laptop.

## 8. Cross-repo contract (only if classification is `api`)
N/A, internal.

## 9. Out of scope
- Choosing which of two conflicting values is correct.
- Alias graphs for people, teams or customers.
- The full corpus.
- LLM-built graphs, except as a later comparison.

## 10. Open questions
- [UNRESOLVED: Where do SKUs and shorthand come from for measurement? Option A: an Aster 7 v3 package that adds retail SKUs and shorthand ("7PM", "the Max") to some documents and questions, generated by Hemanth. Option B: measure only the alias kinds the corpora already hold, and report SKUs and shorthand as untested.]
- [UNRESOLVED: On EnterpriseRAG-Bench, does "common shorthand" include acronyms and their expansions (for example "SSO" and "single sign-on")? That is the only alias kind that corpus is likely to hold, and it is closer to vocabulary than to product names.]
- [UNRESOLVED: Rules only, or also an offline LLM pass that proposes edges for review (row 4)?]
