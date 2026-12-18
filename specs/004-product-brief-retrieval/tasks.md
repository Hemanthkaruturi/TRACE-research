---
id: 004-product-brief-retrieval
spec: spec.md
spec_version: f2e5cfa88afdbe3e8c5996f1af3878f89601951f4eafd795cb5d32243f7766d7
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
- [x] **T006** — Run v2 haystack on the reference host after the RFC-0003 fixes phase.
  - **Files:** `runs/product-haystack-<commit>/`
  - **Done when:** E10 passes (spec §8 step 3)
  - **Covers:** FR-2, NFR-2

- [x] **T007** — Record the question file's hash and label false confidence as not a decision metric; rerun both modes on the regenerated paraphrases.
  - **Files:** `connectors/corpus/product_package.py`, `connectors/search/product_runner.py`, `connectors/results/product_report.py`, `tests/test_product_brief.py`
  - **Done when:** E11 passes (`uv run pytest tests/test_product_brief.py`), then E9 and E10 rerun on the new package
  - **Covers:** FR-5, FR-10

- [x] **T008** — Add S7 hybrid with Qwen3-0.6B, make each chat message its own unit, and run v2.1 standalone and haystack.
  - **Files:** `connectors/search/product_track.py`, `connectors/search/product_runner.py`, `connectors/corpus/product_package.py`, `core/retrieval/corpus.py`, `tests/test_product_brief.py`
  - **Done when:** E2 and E8 pass (`uv run pytest tests/test_product_brief.py`), then E9 and E10 run on v2.1
  - **Covers:** FR-1, FR-3, NFR-2

- [x] **T009** — Report fixes: best system over all tested systems, chat-slice table, data-written takeaways.
  - **Files:** `connectors/results/product_report.py`, `tests/test_product_brief.py`
  - **Done when:** E12 passes
  - **Covers:** FR-11
- [x] **T010** — S8, S9 with ingest-built acronym and attribute expansion, S3 + product match, and selective S7; rerun v2.1 standalone and haystack.
  - **Files:** `core/retrieval/expansion.py`, `config/product_brief.py`, `connectors/search/product_track.py`, `connectors/search/flat_ranker.py`, `tests/test_product_brief.py`
  - **Done when:** E13 and E8 pass, then E9 and E10 rerun on v2.1
  - **Covers:** FR-3, FR-4, NFR-3
- [x] **T011** — Measure Qwen3-0.6B indexing on one L4 GPU under the US$5 cap.
  - **Files:** `connectors/search/gpu_cost.py`, `connectors/results/environment.py`, `entrypoints/cli/pilot.py`
  - **Done when:** the report states USD per 1M indexed tokens on the GPU and on the c3 CPU host for the int8 and full-precision files, the paired quality check of int8 against full precision (and GPU int8 against CPU int8) on the 10M holdout questions, the run's environment, and the GPU VM is deleted
  - **Covers:** NFR-1

- [x] **T012** — Drop S9a and S9b; add document context (title, and title with heading path) to every unit by one rule; run S8 and S3 + product match in both variants; rerun v2.1 standalone and haystack.
  - **Files:** `core/retrieval/corpus.py`, `core/retrieval/product_match.py`, `config/product_brief.py`, `connectors/corpus/product_package.py`, `connectors/search/product_track.py`, `connectors/search/product_runner.py`, `connectors/results/product_report.py`, `tests/test_product_brief.py`
  - **Done when:** E8 and E15 pass, then E9 and E10 rerun on v2.1
  - **Covers:** FR-3, FR-4, NFR-4

## Verification
- [x] **T900** — `groundwork.py verify` passes (format, lint, types, tests)
- [x] **T901** — every FR in the spec maps to at least one completed task
- [x] **T902** — the spec's manual-test section was run by hand and matches
  - **Done by:** Hemanth, 2026-12-18
  - **Step 1 (2026-12-18):** S1 at 8K, original wording, against the package's BM25 smoke test: evidence recall 83.0 vs 82, current 82.9 vs 79, contamination 21.4 vs 20, all values 64.7 vs 76. The all-values gap is two conflict questions, Q36 and Q41, and both trace to ranking against the budget: Q36's "K0 (Lite) is under evaluation" ranks 131 with the budget ending at 130; Q41's "38 languages at launch" ranks 99 with the budget ending at 95. Our matcher and the package's find every anchor at the same ranks, so anchor matching, file names and normalisation are ruled out. The smoke test never fills 8K (characters / 4 and shorter units keep all 200 results inside). Gap accepted (Hemanth).
  - **Step 2 (2026-12-18):** all 12 codenames traced to the package's own statements (PRD title lines, PRD codename statements, the roadmap's codename column).
  - **Step 3 (2026-12-18, Hemanth):** in runs/product-haystack-v21-1a54f7b-c3/report.md, section 2 gives paired differences against S1 BM25 on every row; section 5's false-confidence thresholds are set per mode (BM25, Q56, original wording: 22.283 in haystack against 14.381 standalone); section 8 shows 0 invalid citations and 0 unauthorised units on every row.
- [x] **T903** — foundation docs (ARCHITECTURE/AGENTS/CONTRACTS/PROJECT) updated or explicitly unchanged; `groundwork.py fresh` is clean
