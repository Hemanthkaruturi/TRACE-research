---
id: 004-product-brief-retrieval
spec: spec.md
spec_version: 18c8018f3d3ed6d7eb7c55d5fe0010031f3ff40fa969a93a2264604e93161102
plan: plan.md
created: 2026-12-18
---

# Tasks: Product-brief retrieval track on the Aster 7 package

> One task = one reviewable change, ordered so the suite stays green after each.
> `[P]` marks tasks on disjoint files. Legend: `[ ]` not started · `[~]` in progress · `[x]` done.

- [x] **T001** — Add the package reader, table-aware units and the licence entries.
  - **Files:** `connectors/corpus/product_package.py`, `core/retrieval/corpus.py`, `config/sources.py`, `config/product_brief.py`, `pyproject.toml`, `uv.lock`, `tests/test_product_brief.py`
  - **Done when:** E1, E2 and E3 pass (`uv run pytest tests/test_product_brief.py`)
  - **Covers:** FR-1, FR-9
- [x] **T002** [P] — Add the token-budget scorer, cross-fitting folds, threshold, slices and failure categories.
  - **Files:** `core/retrieval/product_brief.py`, `tests/test_product_brief.py`
  - **Done when:** E4, E5 and E6 pass (`uv run pytest tests/test_product_brief.py`)
  - **Covers:** FR-5, FR-6, NFR-3
- [x] **T003** [P] — Add the codename dictionary and query expansion.
  - **Files:** `core/retrieval/codenames.py`, `tests/test_product_brief.py`
  - **Done when:** E7 passes (`uv run pytest tests/test_product_brief.py`)
  - **Covers:** FR-3, FR-4
- [x] **T004** — Add the product track: systems, modes, controls, run files and report, with the standalone and haystack phases.
  - **Files:** `connectors/search/product_track.py`, `connectors/search/product_runner.py`, `connectors/search/passage_rerank.py`, `connectors/search/fixes_reference.py`, `connectors/results/product_report.py`, `brief_track.py`, `app.py`, `entrypoints/cli/pilot.py`, `tests/test_product_brief.py`
  - **Done when:** E8 passes (`uv run pytest tests/test_product_brief.py`)
  - **Covers:** FR-2, FR-3, FR-4, FR-7, FR-8, NFR-1, NFR-4
- [x] **T005** — Run v2 and v1 standalone on the laptop.
  - **Files:** `runs/product-standalone-<commit>/`
  - **Done when:** E9 passes (spec §8 steps 1–2)
  - **Covers:** FR-2, FR-5, FR-8
- [ ] **T006** — Run v2 haystack on the reference host after the RFC-0003 fixes phase.
  - **Files:** `runs/product-haystack-<commit>/`
  - **Done when:** E10 passes (spec §8 step 3)
  - **Covers:** FR-2, NFR-2

- [ ] **T007** — Record the question file's hash and label false confidence as not a decision metric; rerun both modes on the regenerated paraphrases.
  - **Files:** `connectors/corpus/product_package.py`, `connectors/search/product_runner.py`, `connectors/results/product_report.py`, `tests/test_product_brief.py`
  - **Done when:** E11 passes (`uv run pytest tests/test_product_brief.py`), then E9 and E10 rerun on the new package
  - **Covers:** FR-5, FR-10

- [ ] **T008** — Add S7 hybrid with Qwen3-0.6B, make each chat message its own unit, and run v2.1 standalone and haystack.
  - **Files:** `connectors/search/product_track.py`, `connectors/search/product_runner.py`, `connectors/corpus/product_package.py`, `core/retrieval/corpus.py`, `tests/test_product_brief.py`
  - **Done when:** E2 and E8 pass (`uv run pytest tests/test_product_brief.py`), then E9 and E10 run on v2.1
  - **Covers:** FR-1, FR-3, NFR-2

- [x] **T009** — Report fixes: best system over all tested systems, chat-slice table, data-written takeaways.
  - **Files:** `connectors/results/product_report.py`, `tests/test_product_brief.py`
  - **Done when:** E12 passes
  - **Covers:** FR-11
- [ ] **T010** — S8, S9 with ingest-built acronym and attribute expansion, S3 + product match, and selective S7; rerun v2.1 standalone and haystack.
  - **Files:** `core/retrieval/expansion.py`, `config/product_brief.py`, `connectors/search/product_track.py`, `connectors/search/flat_ranker.py`, `tests/test_product_brief.py`
  - **Done when:** E13 and E8 pass, then E9 and E10 rerun on v2.1
  - **Covers:** FR-3, FR-4, NFR-3
- [ ] **T011** — Measure Qwen3-0.6B indexing on one L4 GPU under the US$5 cap.
  - **Files:** `connectors/search/gpu_cost.py`, `connectors/results/environment.py`, `entrypoints/cli/pilot.py`
  - **Done when:** the report states USD per 1M indexed tokens on the GPU and on the c3 CPU host for the int8 and full-precision files, the paired quality check of int8 against full precision (and GPU int8 against CPU int8) on the 10M holdout questions, the run's environment, and the GPU VM is deleted
  - **Covers:** NFR-1

- [ ] **T012** — Drop S9a and S9b; add document context (title, and title with heading path) to every unit by one rule; run S8 and S3 + product match in both variants; rerun v2.1 standalone and haystack.
  - **Files:** `core/retrieval/corpus.py`, `core/retrieval/product_match.py`, `config/product_brief.py`, `connectors/corpus/product_package.py`, `connectors/search/product_track.py`, `connectors/search/product_runner.py`, `connectors/results/product_report.py`, `tests/test_product_brief.py`
  - **Done when:** E8 and E15 pass, then E9 and E10 rerun on v2.1
  - **Covers:** FR-3, FR-4, NFR-4

## Verification
- [ ] **T900** — `groundwork.py verify` passes (format, lint, types, tests)
- [ ] **T901** — every FR in the spec maps to at least one completed task
- [ ] **T902** — the spec's manual-test section was run by hand and matches
  - **Waiting on:** Hemanth (run manual test)
- [x] **T903** — foundation docs (ARCHITECTURE/AGENTS/CONTRACTS/PROJECT) updated or explicitly unchanged; `groundwork.py fresh` is clean
