---
id: 001-cpu-retrieval-pilot
spec: spec.md
spec_version: 9ce9f69ec967180c3bd12b02f9bb33030f5584427b60b0efe21c54789cd3fd25
created: 2026-12-17
---

# Plan: CPU-only context retrieval pilot

## 1. Approach
- Pin the Onyx and OrgForge releases in the source register. Stream the Onyx Parquet file in bounded batches into a deterministic pool of distractors and collect every mapped gold ID. Use the full OrgForge sample where its labels map to source IDs. Stratify questions by benchmark category before splitting. Use nested corpus tiers around one and three million tokens for Onyx, recording actual counts. Run lexical stress at ten million tokens if the snapshot permits it. (FR-2, FR-3, NFR-2)
- Use Tantivy BM25, flat cosine search with local BGE Micro v2 ONNX embeddings, and reciprocal rank fusion. Compare float and int8 weights where feasible. Use the pinned tokenizer for both input lengths and budget accounting. Treat the Mixedbread xsmall ONNX cross-encoder as a separate experiment on fixed hybrid candidates. Use CPUExecutionProvider and fixed thread counts. Pin both model cards and license files. (FR-2, FR-4, FR-6, NFR-1)
- Test fixed and structure-aware spans, metadata/rules routing cards, and extractive gists. Use clustered dense vectors for hierarchy routing and compare the same candidate budget with direct retrieval. Test heuristic promotion, and LambdaMART trained only on development labels if those contain enough examples. Compare top-k and diversity/deduplication at fixed context budgets. Use allowed-ID candidate sets for synthetic personas. Evaluate duplicate and stale-copy injection in a matched benchmark. (FR-4, FR-5, FR-6)
- Freeze variants on development results. Evaluate the selected variants at held-out tiers, and record stage or ablation cells as unavailable when their reference labels, component, or required resources are absent. (FR-3, FR-6)
- Use a rate card of USD 0.714 per 16-vCPU hour divided by 16, with CPU process time as the numerator rather than laptop elapsed time. Record that this is a normalized estimate independent of provisioning charges. (FR-7) [EC2 reference rate](https://www.doit.com/compute/compute/aws/us-east-1/c7i.4xlarge)

## 2. Affected modules and files
| Role | Files | Responsibility |
| --- | --- | --- |
| Wiring and CLI | `app.py`, `entrypoints/cli/pilot.py` | Parse the output path, assemble connectors and run the pilot. (FR-1) |
| Config | `config/sources.py` | Pin sources, license register inputs, and run settings. (FR-2, FR-7) |
| Corpus connector | `connectors/corpus/releases.py` | Fetch public artifacts and read Parquet and JSONL. (FR-2, FR-3) |
| Index and model connectors | `connectors/search/lexical.py`, `connectors/search/models.py`, `connectors/search/hierarchy.py`, `connectors/search/experiments.py` | BM25, CPU inference, clustering, ranked candidates, and diagnostic comparisons. (FR-4, FR-6) |
| Benchmark core | `core/retrieval/corpus.py`, `core/retrieval/scoring.py`, `core/retrieval/benchmark.py`, `core/retrieval/stages.py` | Sampling, evidence spans, packing, citation and access checks, scoring and comparisons. (FR-3–FR-7) |
| Output connector | `connectors/results/report.py` | Write run artifacts and format the report. (FR-1, FR-6, FR-7) |
| Checks and documentation | `tests/`, `pyproject.toml`, `uv.lock`, `.gitignore`, `ARCHITECTURE.md`, `AGENTS.md`, `CODEMAP.md` | Lock libraries, test the CLI and scoring, keep local artifacts ignored, and document the run. (FR-1, NFR-2, NFR-3) |

## 3. Data model and migrations
Represent sources as immutable document IDs, titles, source types, and text. Evidence spans use half-open Unicode character offsets into the source text and a SHA-256 of that text. Keep normalized index text alongside the original evidence, and never use it for citation offsets. Ranking returns evidence units and scores. Score relevance once per source ID in rank order. No migrations. (FR-4, FR-5)

## 4. Interfaces and contracts
Core accepts typed sources, questions, and ranked units. The report receives measured variants, stage outcomes, and configuration. The output directory contains `report.md`, `results.json`, `splits.json`, and `citations.jsonl`. Use local download caches and separate output paths for independent runs. (FR-1, FR-2, FR-6, FR-7)

## 5. Failure modes and edge cases
Download to a temporary path, then atomically promote a complete artifact. Raise input errors for absent primary labels or incompatible schema. Retain rows for successful variants when an optional model or corpus fails. A missing gold ID, unresolved span, or access violation gets a separate count and is visible under spec §7. (FR-1, FR-2, FR-5, FR-6)

## 6. Test strategy
Use pytest for deterministic sampling, citation validation, filtering, ranking metrics, and artifact writing on in-memory fixtures and local directories. Use the real laptop CLI run for published input compatibility, measured comparisons, and manual citation lookup. (FR-1–FR-7)

## 7. Rollout and rollback
Run locally with `uv sync --locked` and the approved CLI command. Re-run into a new output directory to keep prior results available. No shared service or production release. (FR-1, NFR-3)
