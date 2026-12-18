---
id: 002-retrieval-benchmark-scale
spec: spec.md
spec_version: 1ae36c43eb89b62c95fccf621760c941c5a24d092f635554117afdb9602d42aa
plan: plan.md
created: 2026-12-17
---

# Tasks: Context retrieval benchmark at scale

- [x] **T001** — Add phase dispatch, cohort verification, scoring intervals, and a revisioned report.
  - **Files:** `app.py`, `main.py`, `entrypoints/cli/pilot.py`, `core/retrieval/scale.py`, `connectors/results/scale_report.py`, `tests/test_scale.py`.
  - **Done when:** E1, E2, and E8 pass under pytest and the laptop command.
  - **Covers:** FR-1, FR-2, FR-8
- [x] **T002** — Run laptop model, parser, and annotation diagnostics.
  - **Files:** `config/scale_sources.py`, `connectors/search/`, `connectors/corpus/`, `core/retrieval/annotations.py`, `main.py`, `tests/`, `pyproject.toml`, `uv.lock`.
  - **Done when:** E5 and E6 have numerical laptop results or a recorded model gate.
  - **Covers:** FR-5, FR-6
- [x] **T003** — Wire the routing-card variants and the offline teacher panel.
  - **Files:** `main.py`, `connectors/search/`, `connectors/llm/`, `core/retrieval/scale.py`, `tests/`.
  - **Done when:** E3, E4, E7 and E9 pass with local fixtures before the host run.
  - **Covers:** FR-3, FR-4, FR-7
- [x] **T005** — Add the capped OpenRouter teacher client.
  - **Files:** `config/`, `connectors/llm/`, `main.py`, `entrypoints/cli/pilot.py`, `tests/`.
  - **Done when:** E11 passes with a mocked OpenRouter response.
  - **Covers:** FR-7
- [ ] **T004** — Run the matched CPU reference tiers and the OpenRouter teacher panel.
  - **Files:** Local benchmark report and artifacts in the two phase directories.
  - **Done when:** E10 passes and every required reference cell has a recorded outcome.
  - **Covers:** FR-3, FR-4, FR-7, FR-8

- [x] **T006** — Build BM25 candidate pools for every labelled 10M holdout question and run the open-weight teacher set on them, paired against BM25.
  - **Files:** `core/retrieval/scale.py`, `connectors/search/teacher_pools.py`, `main.py`, `entrypoints/cli/pilot.py`, `tests/test_scale.py`
  - **Done when:** E12 passes (`uv run pytest tests/test_scale.py`), then the teacher stage finishes or stops at the cap
  - **Covers:** FR-7, NFR-1

## Verification
- [ ] **T900** — `groundwork.py verify` passes.
- [ ] **T901** — Every functional requirement maps to a completed task.
- [ ] **T902** — Run and inspect the laptop and reference manual checks in spec §8.
  - **Waiting on:** Hemanth (supplied reference hosts)
- [ ] **T903** — Update architecture, code map, and commands and confirm foundation freshness.
