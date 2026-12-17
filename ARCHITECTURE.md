# memondemand — Architecture

> High-level technical truth. Names used here are the names used everywhere else — do not
> invent parallel vocabulary. Update in the same change as the thing it describes.

## Overview
The pilot is a local Python command-line application for measuring context retrieval on a CPU. [The approved pilot decision](DECISIONS/RFC-0001-cpu-retrieval-pilot.md) defines the scope.

[The approved scale benchmark decision](DECISIONS/RFC-0002-retrieval-benchmark-scale.md) adds planned laptop diagnostics, reference CPU results at larger corpora, and an offline GPU teacher comparison.

```text
Public releases -> local corpus -> retrieval variants -> scored run -> report
```

## Components and repositories
| Component | Responsibility | Tech | Owner |
| --- | --- | --- | --- |
| Command-line entry point | Accept benchmark settings and report the run status | Python | Hemanth |
| Benchmark core | Compare retrieval methods against published evidence labels | Python | Hemanth |
| Connectors | Read public data and model releases and write local run files | Python and local files | Hemanth |

## Data flow
The pilot stages pinned public releases locally. The benchmark indexes evidence units, runs questions in a fixed split, and records quality, elapsed time, CPU time, and citation checks. The report compares results and identifies conditions that the pilot could assess.

## Tech stack and tools
The environment uses Python 3.12 and `uv`. PyArrow reads public corpus releases. Tantivy serves BM25 and ONNX Runtime serves the dense encoder and reranker on CPU. NumPy, scikit-learn, and LightGBM support flat search, clustering, and promotion. Ruff, mypy, and pytest are the development tools.

## Deployment and environments
The pilot runs on the requester's laptop CPU. It has no deployment pipeline or production environment.

## Boundaries and contracts
Public releases enter through connectors. The core receives evidence units, questions, and reference labels. Each run writes `report.md`, `results.json`, `splits.json`, and `citations.jsonl`, plus local Tantivy files.

## Cross-cutting concerns
Citations identify the source, span, and version of each retrieved unit. Run logs record provenance of inputs, quality, timing, and estimated cost. Model inference runs locally without API credentials.

## Local development
Run `uv sync --locked` to install and `uv run python app.py --output runs/pilot` to benchmark. Use a fresh output directory for each run. Pinned releases are reused from `.pilot-cache/`. Run the checks listed in `AGENTS.md` for code changes.
