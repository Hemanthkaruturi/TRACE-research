---
id: 006-efficiency-round
spec: spec.md
spec_version: 7e73b254a29c3ac4154c24f7a04d696c618495e6b8608bd18b9798f5f7200315
plan: plan.md
created: 2026-12-20
---

# Tasks: Efficiency round for the cross-domain default

> One task = one reviewable change, ordered so the suite stays green after each.
> `[P]` marks tasks on disjoint files. Legend: `[ ]` not started · `[~]` in progress · `[x]` done.
> Mark a task `[x]` only after its "done when" is verified.
> "Done when" names the proof — the eval ids and the command that runs them — never the behaviour again (the spec owns that).

## Build (laptop)
- [ ] **T001** [P] — Alias expansion name list built once
  - **Files:** core/retrieval/aliases.py, tests/test_efficiency.py
  - **Done when:** E1 passes; spec 005's tests still pass (`uv run pytest`)
  - **Covers:** FR-1
- [ ] **T002** [P] — Token-budget, length-bucketed document batching
  - **Files:** connectors/search/scale_models.py, config/confirmation.py, tests/test_efficiency.py
  - **Done when:** E2, E3 pass (`uv run pytest tests/test_efficiency.py`)
  - **Covers:** FR-2
- [ ] **T003** — S7 as a seventh system
  - **Files:** connectors/search/domain_runner.py, config/confirmation.py, tests/test_efficiency.py
  - **Done when:** E4 passes; spec 005's end-to-end test still passes (`uv run pytest`)
  - **Covers:** FR-7
- [ ] **T004** [P] — Rule 3 as amended
  - **Files:** core/retrieval/confirmation.py, tests/test_efficiency.py
  - **Done when:** E5, E6 pass (`uv run pytest tests/test_efficiency.py`)
  - **Covers:** FR-8
- [ ] **T005** — Equivalence checks and their phase
  - **Files:** connectors/results/equivalence.py, confirmation_track.py, entrypoints/cli/pilot.py, tests/test_efficiency.py
  - **Done when:** E7 passes (`uv run pytest tests/test_efficiency.py`)
  - **Covers:** FR-3, FR-4
- [ ] **T006** — The efficiency report
  - **Files:** connectors/results/efficiency_report.py, confirmation_track.py, entrypoints/cli/pilot.py, tests/test_efficiency.py
  - **Done when:** E8 passes (`uv run pytest tests/test_efficiency.py`)
  - **Covers:** FR-9

## Runs
- [ ] **T010** — Check 1 on the laptop for every scored domain, then the freeze move
  - **Files:** runs/efficiency/equivalence/, config/frozen.json
  - **Done when:** E9 records exist for every scored domain and `check_freeze()` passes on the new commit
  - **Covers:** FR-3, NFR-3
- [ ] **T011** — L4 session: check 2 per domain; fresh NQ and ERB 10M cost runs
  - **Files:** runs/efficiency/equivalence/, runs/efficiency/l4-cost/
  - **Done when:** E10 and E11 records copied back with matching hashes; the VM is deleted
  - **Covers:** FR-3, FR-5, NFR-1, NFR-4
- [ ] **T012** — c3 session: every scored domain, seven systems, all wordings
  - **Files:** runs/efficiency/c3/
  - **Done when:** E12 records copied back with matching hashes; the VM is deleted
  - **Covers:** FR-4, FR-6, FR-7, NFR-1, NFR-4
- [ ] **T013** — Check 3, re-scoring decisions and the report
  - **Files:** runs/efficiency/equivalence/, runs/efficiency/REPORT.md
  - **Done when:** E13 holds and `runs/efficiency/REPORT.md` is committed
  - **Covers:** FR-3, FR-4, FR-8, FR-9

## Verification
- [ ] **T900** — `groundwork.py verify` passes (format, lint, types, tests)
- [ ] **T901** — every FR in the spec maps to at least one completed task
- [ ] **T902** — the spec's manual-test section was run by hand and matches
  - **Waiting on:** Hemanth (run manual test)
- [ ] **T903** — foundation docs (ARCHITECTURE/AGENTS/CONTRACTS/PROJECT) updated or explicitly unchanged; `groundwork.py fresh` is clean
