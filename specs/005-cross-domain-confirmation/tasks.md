---
id: 005-cross-domain-confirmation
spec: spec.md
spec_version: 87daa2674c5b3dae6bf66a4f201f67415530e5532cca533cb1befccc2587a41f
plan: plan.md
created: 2026-12-18
---

# Tasks: Cross-domain confirmation of the default retriever

> One task = one reviewable change, ordered so the suite stays green after each.
> `[P]` marks tasks on disjoint files. Legend: `[ ]` not started · `[~]` in progress · `[x]` done.
> Mark a task `[x]` only after its "done when" is verified.
> "Done when" names the proof — the eval ids and the command that runs them — never the behaviour again (the spec owns that).

## Build (laptop)
- [x] **T001** — Licence register for the domains, and refusal without an entry
  - **Files:** config/sources.py, config/domains.py, connectors/corpus/domain_sources.py, tests/test_confirmation.py
  - **Done when:** E12 passes (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-13
- [x] **T002** [P] — Title rule from the dataset's title field, and the no-title frame for S1 and C1
  - **Files:** core/retrieval/context.py, tests/test_confirmation.py
  - **Done when:** E1, E3 pass; spec 004's tests still pass (`uv run pytest`)
  - **Covers:** FR-2, FR-4
- [x] **T003** [P] — HTML and plain-text readers
  - **Files:** connectors/corpus/web_text.py, tests/test_confirmation.py
  - **Done when:** E8, E13 pass (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-1
- [x] **T004** [P] — Generalised alias graph
  - **Files:** core/retrieval/aliases.py, tests/test_confirmation.py
  - **Done when:** E2, E14 pass (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-3
- [x] **T005** [P] — Confirmation statistics and the decision rule
  - **Files:** core/retrieval/confirmation.py, config/confirmation.py, tests/test_confirmation.py
  - **Done when:** E4, E15 pass (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-9, FR-10
- [ ] **T006** — Dataset loaders and seeded samples
  - **Files:** connectors/corpus/domain_sources.py, tests/test_confirmation.py
  - **Done when:** E9, E16 pass with local fixture files (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-1, FR-5
- [ ] **T007** — Five-system domain runner with GPU or CPU indexing and crowding diagnostics
  - **Files:** connectors/search/domain_runner.py, core/retrieval/product_brief.py, tests/test_confirmation.py
  - **Done when:** E7, E17 pass (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-4, FR-8
- [ ] **T008** — Freeze check
  - **Files:** connectors/results/freeze.py, tests/test_confirmation.py
  - **Done when:** E5 passes (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-12
- [ ] **T009** — Paraphrase sample and review sheet, blind-question forms and labelling sheets, alias precision sheet
  - **Files:** connectors/corpus/sheets.py, tests/test_confirmation.py
  - **Done when:** E6, E10 pass (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-6, FR-7
- [ ] **T010** — Report and CLI phases
  - **Files:** connectors/results/confirmation_report.py, entrypoints/cli/pilot.py, main.py, tests/test_confirmation.py
  - **Done when:** E11 passes; `groundwork.py verify` passes; codemap regenerated
  - **Covers:** FR-11
  - **Carried warning (Hemanth, 2026-12-18):** list in the warnings section, and track across domains, Aster 7 v2.1's S8 with title context against S8 at 8K on paraphrases: evidence recall −5.9 [−12.8, 0.4] while current recall rose +5.3 [0.0, 13.2] (runs/product-haystack-v21-1a54f7b-c3).
- [ ] **T011** — Laptop dry run: SciFact and ArguAna, all five systems, CPU indexing
  - **Files:** none (run folder)
  - **Done when:** spec §8 steps 2–4 done by hand; the run's report has every section
  - **Covers:** FR-1, FR-4, FR-8, FR-11

## Gates and runs
- [ ] **T012** — G0: register revisions, draw samples, write `config/frozen.json`, commit
  - **Files:** config/domains.py, config/frozen.json
  - **Done when:** `--phase register` reports every dataset with revision and verdict; the freeze commit is recorded
  - **Covers:** FR-12, FR-13
  - **Waiting on:** Hemanth (writer and labeller role codes, EDGAR User-Agent, MultiHop-RAG legal answer)
- [ ] **T013** — G1: ingest and index every domain on one L4 spot VM; alias precision sheets reviewed
  - **Files:** none (run folder)
  - **Done when:** parser failures under 1% per format and alias precision at least 90% per domain, in the report's gate records
  - **Covers:** FR-1, FR-3, NFR-1, NFR-2
  - **Waiting on:** Hemanth (alias precision review)
- [ ] **T014** — Main runs on c3, original questions
  - **Files:** none (run folder)
  - **Done when:** every domain × system × budget cell measured, environment recorded
  - **Covers:** FR-4, FR-5, FR-8, NFR-3
- [ ] **T015** — Confirmation runs: blind questions and accepted paraphrases
  - **Files:** none (run folder)
  - **Done when:** every domain has blind and paraphrase cells, or the report says why not
  - **Covers:** FR-6, FR-7
  - **Waiting on:** Hemanth (writers, labellers and paraphrase reviewer)
- [ ] **T016** — G2: report and decision
  - **Files:** none (run folder)
  - **Done when:** the report states the outcome per RFC-0006 §4
  - **Covers:** FR-9, FR-10, FR-11

## Verification
- [ ] **T900** — `groundwork.py verify` passes (format, lint, types, tests)
- [ ] **T901** — every FR in the spec maps to at least one completed task
- [ ] **T902** — the spec's manual-test section was run by hand and matches
  - **Waiting on:** Hemanth (run manual test)
- [ ] **T903** — foundation docs (ARCHITECTURE/AGENTS/CONTRACTS/PROJECT) updated or explicitly unchanged; `groundwork.py fresh` is clean
