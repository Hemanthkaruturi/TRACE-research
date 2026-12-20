# memondemand — Architecture

> High-level technical truth. Names used here are the names used everywhere else — do not
> invent parallel vocabulary. Update in the same change as the thing it describes.

## Overview
The pilot is a local Python command-line application for measuring context retrieval on a CPU. [The approved pilot decision](DECISIONS/RFC-0001-cpu-retrieval-pilot.md) defines the scope.

[The approved scale benchmark decision](DECISIONS/RFC-0002-retrieval-benchmark-scale.md) adds three phases of `--benchmark scale`. `laptop` runs the cohort audit and model, parser and annotation diagnostics. `reference` runs matched 10M, 20M and full-corpus tiers on a supplied CPU, including routing-card hierarchies that promote original evidence units. `teacher` scores a frozen candidate panel with a large open model on a supplied GPU.

[RFC-0003](DECISIONS/RFC-0003-retrieval-fixes-and-paraphrase.md) adds two more scale phases:
- `paraphrase` rewrites the holdout questions through OpenRouter under a US$2 cap.
- `fixes` reruns 10M and 20M with the best-passage reranker, Qwen3 embeddings, flat LambdaMART, fields-only routing cards and a dense passage probe, without gists or entity resolution.

[RFC-0004](DECISIONS/RFC-0004-product-brief-retrieval-track.md) adds a second track, `--benchmark product`:
- **Packages:** generated product-brief packages (`aster7_v2.1/` and `aster7_v2/`, and `aster7/` as a regression check). They are generated data, changed only by their own generator scripts and excluded from lint, types and tests.
- **Reading:** each package is read with its own reference extractor's rules. Table rows are kept with their headers.
- **Phases:** `standalone` runs systems S1–S6 and two controls over the package alone. `haystack` runs them over the package added to the RFC-0002 10M tier.
- **Scoring:** the package's own matching rules, with the budget counted in real tokens and 2-fold cross-fitting.

[RFC-0006](DECISIONS/RFC-0006-cross-domain-confirmation.md) adds `--benchmark confirmation`, which runs the same seven systems (S1, S1t, S7, S7t, S8, S8t, C1) over several public domains with no per-domain tuning. Documents are indexed on a GPU and queried on the CPU reference host (constitution 1.1.0). Every scored run must match the committed freeze in `config/frozen.json`. Model grading runs in isolated Claude Code sessions, and its records are kept with the runs. [RFC-0007](DECISIONS/RFC-0007-efficiency-round.md) adds the `equivalence-*` phases, which check that an efficiency change leaves alias expansions, vectors and 8K context sets unchanged.

`docs/` holds the research plans and the evaluation method behind these decisions, as PDFs for reading.

```text
Public releases -> local corpus -> retrieval variants -> scored run -> report
```

## Components and repositories
| Component | Responsibility | Tech | Owner |
| --- | --- | --- | --- |
| Command-line entry point | Accept benchmark settings and report the run status | Python | Hemanth |
| Benchmark core | Compare retrieval methods against published evidence labels | Python | Hemanth |
| Connectors | Read public data and model releases and write local run files | Python and local files | Hemanth |
| Product-brief packages | Generated product documents, questions and gold evidence, with their own extractor and scorer | Python generator scripts; office, PDF, email and chat files | Hemanth |

## Data flow
The pilot stages pinned public releases locally. The benchmark indexes evidence units, runs questions in a fixed split, and records quality, elapsed time, CPU time, and citation checks. The report compares results and identifies conditions that the pilot could assess.

## Tech stack and tools
The environment uses Python 3.12 and `uv`. PyArrow reads public corpus releases. Tantivy serves BM25 and ONNX Runtime serves the dense encoder and reranker on CPU. NumPy, scikit-learn, and LightGBM support flat search, clustering, and promotion. httpx calls release hosts, loopback model servers and OpenRouter. pypdf, python-docx, python-pptx and openpyxl read product-brief packages at the versions each package pins, ReportLab builds raw-format fixtures, and threadpoolctl pins CPU threads. Ruff, mypy, and pytest are the development tools.

## Deployment and environments
The pilot runs on the requester's laptop CPU. It has no deployment pipeline or production environment.

## Boundaries and contracts
Public releases enter through connectors. The core receives evidence units, questions, and reference labels. Each run writes `report.md`, `results.json`, `splits.json`, and `citations.jsonl`, plus local Tantivy files. A product-brief run writes `report.md`, `results.json` and one run file per system, mode and wording in `runs/`. The run files are in the package's run-file format, so the package's own `eval/score.py` can recompute every number. Product packages enter only through `connectors/corpus/product_package.py`, which refuses a package whose corpus hash differs from the register in `config/sources.py`.

## Cross-cutting concerns
Citations identify the source, span, and version of each retrieved unit. Run logs record provenance of inputs, quality, timing, and estimated cost. Retrieval, gist and serving models run locally without API credentials. The gist model and the optional local teacher are reached only through a loopback `llama-server` whose loaded weights are checked against the pinned file. The evaluation-only teacher runs through OpenRouter by default (`connectors/llm/openrouter.py`), pinned to one provider, with `OPENROUTER_API_KEY` read in `config/teachers.py` and a US$10 cap checked before every request. Teacher output keeps only supplied source IDs and counts invented ones.

## Local development
Run `uv sync --locked` to install and `uv run python app.py --output runs/pilot` to benchmark. For the scale laptop phase, start the pinned gist model with `llama-server` on a loopback port and run `uv run python app.py --benchmark scale --phase laptop --gist-port <port> --output runs/<name>`. For the product-brief track, run `uv run python app.py --benchmark product --phase standalone --package aster7_v2 --output runs/<name>`. Use a fresh output directory for each run. Pinned releases are reused from `.pilot-cache/`. Run the checks listed in `AGENTS.md` for code changes.
