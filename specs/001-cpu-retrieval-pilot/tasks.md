---
id: 001-cpu-retrieval-pilot
spec: spec.md
spec_version: 9ce9f69ec967180c3bd12b02f9bb33030f5584427b60b0efe21c54789cd3fd25
plan: plan.md
created: 2026-12-17
---

# Tasks: CPU-only context retrieval pilot

- [x] **T001** — Prepare corpus, source gate, and scoring.
  - **Files:** `config/sources.py`, `connectors/corpus/releases.py`, `core/retrieval/corpus.py`, `core/retrieval/scoring.py`, `tests/test_scoring.py`, `pyproject.toml`, `uv.lock`, `.gitignore`.
  - **Done when:** E2–E6 and E10 pass with `uv run pytest`.
  - **Covers:** FR-2, FR-3, FR-4, FR-5
- [x] **T002** — Run flat variants, stage comparisons, and report.
  - **Files:** `app.py`, `entrypoints/cli/pilot.py`, `connectors/search/`, `core/retrieval/benchmark.py`, `core/retrieval/stages.py`, `connectors/results/report.py`, `tests/test_benchmark.py`.
  - **Done when:** E1, E7–E9 and E11 pass with the command in spec §8 and local pytest fixtures.
  - **Covers:** FR-1, FR-4, FR-5, FR-6, FR-7

## Verification
- [x] **T900** — `groundwork.py verify` passes.
- [x] **T901** — Every functional requirement maps to a completed task.
- [x] **T902** — Run the manual test in spec §8 and inspect its report, inputs, and citation example.
  - **Waiting on:** Hemanth (owner for manual verification)
- [x] **T903** — Update `ARCHITECTURE.md`, `AGENTS.md`, and `CODEMAP.md`, then confirm freshness.
