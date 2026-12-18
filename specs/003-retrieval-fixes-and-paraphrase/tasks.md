---
id: 003-retrieval-fixes-and-paraphrase
spec: spec.md
spec_version: 32cda95bf927ec344c9c2ad0610e57615c82161ce3120dc00e53cabb1b01b076
plan: plan.md
created: 2026-12-18
---

# Tasks: Retrieval fixes, flat learned ranking and paraphrased questions

> One task = one reviewable change, ordered so the suite stays green after each.
> `[P]` marks tasks on disjoint files. Legend: `[ ]` not started · `[~]` in progress · `[x]` done.

- [x] **T001** — Add overlap words, tercile cuts and paired question-set differences.
  - **Files:** `core/retrieval/overlap.py`, `core/retrieval/scale.py`, `tests/test_fixes.py`
  - **Done when:** E1 and E7 pass (`uv run pytest tests/test_fixes.py`)
  - **Covers:** FR-1, FR-5
- [x] **T002** — Add the capped paraphrase and check stage with its phase.
  - **Files:** `config/paraphrase.py`, `connectors/llm/paraphrase_run.py`, `main.py`, `entrypoints/cli/pilot.py`, `tests/test_fixes.py`
  - **Done when:** E2, E3 and E4 pass (`uv run pytest tests/test_fixes.py`)
  - **Covers:** FR-1, NFR-1
- [x] **T003** — Add best-passage reranking and the flat LambdaMART ranker.
  - **Files:** `connectors/search/flat_ranker.py`, `connectors/search/scale_models.py`, `tests/test_fixes.py`
  - **Done when:** E5 and E6 pass (`uv run pytest tests/test_fixes.py`)
  - **Covers:** FR-2, FR-3, NFR-3
- [x] **T004** — Add the fixes phase: baseline loading, variant suite, failed cells and report tables.
  - **Files:** `connectors/search/fixes_reference.py`, `connectors/results/scale_report.py`, `main.py`, `entrypoints/cli/pilot.py`, `tests/test_fixes.py`
  - **Done when:** E8, E9 and E10 pass (`uv run pytest tests/test_fixes.py`)
  - **Covers:** FR-2, FR-4, FR-5, FR-6, NFR-2
- [~] **T007** — Apply the stricter paraphrase rules and regenerate the paraphrases.
  - **Files:** `core/retrieval/overlap.py`, `connectors/llm/paraphrase_run.py`, `tests/test_fixes.py`
  - **Done when:** E13 passes (`uv run pytest tests/test_fixes.py`) and Hemanth's fresh review of 40 is recorded
  - **Covers:** FR-1
- [x] **T006** — Add the 10M dense passage-size and prefix probe.
  - **Files:** `connectors/search/fixes_reference.py`, `connectors/search/scale_models.py`, `tests/test_fixes.py`
  - **Done when:** E12 passes (`uv run pytest tests/test_fixes.py`)
  - **Covers:** FR-7
- [ ] **T005** — Run the paraphrase stage and the 10M and 20M fixes suite on the reference host.
  - **Files:** run directories only
  - **Done when:** E11 is checked by hand (spec §8)
  - **Covers:** FR-1, FR-2, FR-5, FR-6, FR-7, NFR-2

- [x] **T008** — Report paraphrased results on the rewrites accepted in review, and the unreviewed rest separately.
  - **Files:** `core/retrieval/scale.py`, `connectors/results/scale_report.py`, `main.py`, `entrypoints/cli/pilot.py`, `tests/test_fixes.py`
  - **Done when:** E14 passes (`uv run pytest tests/test_fixes.py`)
  - **Covers:** FR-8

## Verification
- [ ] **T900** — `groundwork.py verify` passes (format, lint, types, tests)
- [ ] **T901** — every FR in the spec maps to at least one completed task
- [ ] **T902** — the spec's manual-test section was run by hand and matches
  - **Waiting on:** Hemanth (review of the 40 rewrites)
- [ ] **T903** — foundation docs (ARCHITECTURE/AGENTS/CONTRACTS/PROJECT) updated or explicitly unchanged; `groundwork.py fresh` is clean
