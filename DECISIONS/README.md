# Decisions — memondemand

An RFC records a **decision**, not status or progress. Once built, the outcome is kept as an
ADR (`ADR-NNNN-slug.md`). Numbers never change or get reused.

| ID | Title | State | Notes |
| --- | --- | --- | --- |
| RFC-0001 | [CPU-only context retrieval pilot](RFC-0001-cpu-retrieval-pilot.md) | Implemented | Local benchmark on public enterprise samples |
| RFC-0002 | [Context retrieval benchmark at scale](RFC-0002-retrieval-benchmark-scale.md) | Approved | Matched scale comparisons and a small-model routing hierarchy |
| RFC-0003 | [Retrieval fixes, flat learned ranking and paraphrased questions](RFC-0003-retrieval-fixes-and-paraphrase.md) | Approved | Reranker and embedder fixes, flat LambdaMART, paraphrased questions on 10M and 20M |
| RFC-0004 | [Product-brief retrieval track on the Aster 7 package](RFC-0004-product-brief-retrieval-track.md) | Approved | Second track: conflicts, staleness, codenames and contamination on generated product files |
| RFC-0005 | [Alias graph built at ingestion](RFC-0005-alias-graph.md) | Superseded by RFC-0006 | Codenames, model names, SKUs and shorthand mapped to products, measured on both tracks |
| RFC-0006 | [Cross-domain confirmation of the default retriever](RFC-0006-cross-domain-confirmation.md) | Approved | S8 with title context against BM25 in six domains, frozen, with a decision rule fixed before any run |
| RFC-0007 | [Efficiency round for the cross-domain default](RFC-0007-efficiency-round.md) | Approved | Alias names built once and length-bucketed batching, proven equivalent, then cost and latency re-measured; rule 3 gap closed with S7 |
| RFC-0008 | [Test title context separately for BM25 and dense retrieval](RFC-0008-asymmetric-hybrid-titles.md) | Draft | Compare the two mixed title settings with S7 and S7t; no change to the default |
