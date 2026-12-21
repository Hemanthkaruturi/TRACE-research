# TRACE: low-cost context retrieval research

This repository holds a benchmark, and its results, for choosing a context retrieval engine that is cheap, fast and cites its sources exactly. Each retriever gets a question and a token budget. It returns the evidence units that fit the budget, each with a citation that resolves to the exact source span and version.

## Result

The recommended engine is **S7**: BM25 and a small open embedding model over structure-aware text units, merged by reciprocal rank fusion and packed into a token budget. It uses no title context and no alias graph by default.

| Measure | S7 | Limit |
| --- | --- | --- |
| Evidence recall at 8K tokens, average gain over BM25 (7 collections) | +8.6 points (95% interval +7.4 to +9.9) | interval above zero |
| Query latency, p95 for queries up to 64 tokens, CPU | 136–175 ms | 300 ms |
| Indexing cost, NVIDIA L4 | $0.023–$0.036 per 1M tokens | $0.05 |
| Citations checked in the final runs | 1,837,554, none invalid | 0 invalid |

The results are AI-graded with a same-family cross-check and have not been verified by a human. Three rows whose spot checks failed are left out of every claim. Title context and wrong-product context are still open questions. [`runs/efficiency/REPORT.md`](runs/efficiency/REPORT.md) is the final report, with its caveats, the rows left out and the future work.

[Hybrid recall with and without titles](docs/hybrid-title-comparison.md) compares S7t with S7 on the previously scored questions. This exploratory comparison does not change the default.

### S7 settings

| Part | Setting |
| --- | --- |
| Units | Split by structure (paragraphs, table rows with headers, messages, slides), at most 256 tokens. Each unit keeps its source, character span and version hash. |
| Lexical ranker | BM25 (Tantivy) over unit text, top 256 |
| Dense ranker | Qwen3-Embedding-0.6B (ONNX), last-token pooling, first 384 dimensions L2-normalised, float32, query instruction prefix, 272-token cap, exact search, top 256 |
| Fusion | Reciprocal rank fusion, k = 60 |
| Packing | Units in fused order until the budget is spent; the first unit always counts |

## Collections

The collections are EnterpriseRAG-Bench (10M and 20M tokens), BeIR ArguAna, NQ and SciFact, LegalBench-RAG, and the generated Aster 7 product briefs (`aster7_v2.1/`). Each was tested with its original questions and, where the questions were written from the documents, with paraphrases that keep every name. Seven systems were compared under a decision rule that was fixed before any result: S1, S1t, S7, S7t, S8, S8t and C1. Wikinews and SEC 10-K scoring is deferred to [`specs/007-deferred-blind-domains`](specs/007-deferred-blind-domains).

## History

| RFC | Question | Outcome |
| --- | --- | --- |
| [0001](DECISIONS/RFC-0001-cpu-retrieval-pilot.md) | Which CPU methods deserve a larger benchmark? | BM25 stays the default |
| [0002](DECISIONS/RFC-0002-retrieval-benchmark-scale.md) | Does a routing hierarchy pay off at 10M and 20M tokens? | No; routing cards and dense-only retrieval closed |
| [0003](DECISIONS/RFC-0003-retrieval-fixes-and-paraphrase.md) | Fixes, and paraphrased questions | BM25 loses 31.7 points on paraphrases, the hybrid 20.7 |
| [0004](DECISIONS/RFC-0004-product-brief-retrieval-track.md) | Product briefs: stale, conflicting and wrong-product facts | The hybrid with aliases and titles leads |
| [0005](DECISIONS/RFC-0005-alias-graph.md) | An alias graph built at ingestion | Merged into 0006 |
| [0006](DECISIONS/RFC-0006-cross-domain-confirmation.md) | Does a frozen configuration beat BM25 on unseen collections? | No clear losses, but efficiency limits failed; titles dropped |
| [0007](DECISIONS/RFC-0007-efficiency-round.md) | Can the hybrid meet the latency and cost limits unchanged? | Yes; S7 is the default |

The `research-v1` tag marks the finished research.

## Layout

| Path | Holds |
| --- | --- |
| `entrypoints/`, `app.py`, `main.py` | The command line and run sequencing |
| `core/retrieval/` | Units, scoring, fusion, packing, access and citation checks |
| `connectors/` | Dataset downloads and licence checks, search indexes, model inference, reports |
| `config/` | Pinned dataset and model revisions, frozen settings (`config/frozen.json`) |
| `DECISIONS/`, `specs/` | RFCs, and the spec, plan, tasks and evals for each stage |
| `runs/` | Reports, decision logs and grading records (bulky rankings are kept outside git) |
| `aster7*/` | Generated product-brief packages, changed only through their generator scripts |
| `docs/` | Research plans and the evaluation method (PDF) |
| `tests/` | Tests |

[`ARCHITECTURE.md`](ARCHITECTURE.md) describes the internals and [`CODEMAP.md`](CODEMAP.md) maps the code.

## Running

You need Python 3.12 or later and [uv](https://docs.astral.sh/uv/).

```sh
uv sync --locked
uv run python app.py --output runs/pilot            # CPU pilot
uv run python app.py --benchmark confirmation --phase domain --domain <name> --output runs/<name>
uv run pytest
```

Use a fresh output directory for each run. Datasets and models are downloaded at pinned revisions and cached in `.pilot-cache/`. Phases that call a hosted model need the keys listed in `.env.example`; put them in a local `.env`, which git ignores. [`ARCHITECTURE.md`](ARCHITECTURE.md) lists the phases for each benchmark.

## Licences

Every dataset passed a licence check for commercial use before it was used. Its licence and revision are recorded in `config/`. The embedding model is Qwen3-Embedding-0.6B (Apache-2.0).
