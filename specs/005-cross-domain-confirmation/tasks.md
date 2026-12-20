---
id: 005-cross-domain-confirmation
spec: spec.md
spec_version: b54e9b97dd117d259cf21d09358701acf2619e4e589b04b5a21779d85ef1be1a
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
- [x] **T006** — Dataset loaders and seeded samples
  - **Files:** connectors/corpus/domain_sources.py, tests/test_confirmation.py
  - **Done when:** E9, E16 pass with local fixture files (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-1, FR-5
- [x] **T007** — Five-system domain runner with GPU or CPU indexing and crowding diagnostics
  - **Files:** connectors/search/domain_runner.py, core/retrieval/product_brief.py, tests/test_confirmation.py
  - **Done when:** E7, E17 pass (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-4, FR-8
- [x] **T008** — Freeze check
  - **Files:** connectors/results/freeze.py, tests/test_confirmation.py
  - **Done when:** E5 passes (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-12
- [x] **T009** — Paraphrase sample and review sheet, blind-question forms and labelling sheets, alias precision sheet
  - **Files:** connectors/corpus/sheets.py, tests/test_confirmation.py
  - **Done when:** E6, E10 pass (`uv run pytest tests/test_confirmation.py`)
  - **Covers:** FR-6, FR-7
- [x] **T010** — Report and CLI phases
  - **Files:** connectors/results/confirmation_report.py, entrypoints/cli/pilot.py, main.py, tests/test_confirmation.py
  - **Done when:** E11 passes; `groundwork.py verify` passes; codemap regenerated
  - **Covers:** FR-11
  - **Carried warning (Hemanth, 2026-12-18):** list in the warnings section, and track across domains, Aster 7 v2.1's S8 with title context against S8 at 8K on paraphrases: evidence recall −5.9 [−12.8, 0.4] while current recall rose +5.3 [0.0, 13.2] (runs/product-haystack-v21-1a54f7b-c3).
- [x] **T011** — Dry run: SciFact and ArguAna, all five systems; documents embedded on one L4 GPU, queries on the CPU reusing those vectors (constitution 1.1.0)
  - **Files:** none (run folder)
  - **Done when:** spec §8 step 2 done by hand; the run's report has every section
  - **Done (2026-12-19):** runs/gpu2-scifact and runs/gpu2-arguana (L4, commit cb9f84c), runs/dry-scifact-laptop2 and runs/dry-arguana-laptop (CPU queries), report runs/dry-report; S1 and S1t index text checked on 3 SciFact units. Spec §8 steps 3–4 belong to T902.
  - **Covers:** FR-1, FR-4, FR-8, FR-11

## Gates and runs
- [x] **T018** — Add S8 (no title context) and the amended title rule; flag S7t below S1 in the report
  - **Files:** config/confirmation.py, connectors/search/domain_runner.py, core/retrieval/confirmation.py, connectors/results/confirmation_report.py, tests/test_confirmation.py
  - **Done when:** E17, E26 pass; `groundwork.py verify` passes
  - **Covers:** FR-4, FR-10, FR-11
- [x] **T017** — Before the freeze: retime S7t and S8t on the c3 with full-precision and int8 query encoders; report p50 and p95 by query length
  - **Files:** none (run folder)
  - **Done when:** both encoders' latency-by-length tables are in a report from the c3 host
  - **Covers:** FR-8, NFR-1
  - **Done (2026-12-19):** c3-highcpu-22, 16 threads, commit 4793099; runs/c3-{scifact,arguana}-{full,int8}, reports runs/c3-report-full and runs/c3-report-int8. Full precision: p95 155–180 ms on queries up to 64 tokens, 393–400 ms over 64. int8 was slower (p95 300–1,003 ms up to 64 tokens) with the same recall. 177 of ArguAna's 500 queries are longer than the encoder's 272-token cap.
- [x] **T012** — G0: register revisions, draw samples, write `config/frozen.json`, commit
  - **Files:** config/domains.py, config/frozen.json, config/questions/, connectors/results/freeze.py, confirmation_track.py
  - **Done when:** E28 passes; `--phase freeze` writes every domain's question sample and `config/frozen.json` with the code commit; both are committed
  - **Covers:** FR-12, FR-13
  - **Inputs (Hemanth, 2026-12-19):** role codes W1–W3, L1–L2, F1 in `config/confirmation.py`; news is Wikinews, pinned to dump 20261201; MultiHop-RAG no longer blocks G0
  - **After:** T017
  - **Waiting on:** Hemanth (the EDGAR User-Agent value)
- [x] **T019** — G1 amendment: generic alias span fix; rebuild every alias graph; fresh 50-alias sheets with seed 20261219; move the freeze to the amended commit
  - **Files:** core/retrieval/aliases.py, config/confirmation.py, connectors/corpus/sheets.py, connectors/results/freeze.py, tests/test_confirmation.py, config/frozen.json
  - **Done when:** E29 passes; `runs/g1-alias-sheets-2/` holds a sheet per domain; `config/frozen.json` names the amended commit and lists the amendment
  - **Covers:** FR-3, FR-12
- [x] **T020** — G1 rating step: rater copies, settlement sheet, settled precision by domain and kind, and a G1 failure in the decision
  - **Files:** core/retrieval/alias_gate.py, connectors/corpus/alias_ratings.py, connectors/results/confirmation_report.py, core/retrieval/confirmation.py, confirmation_track.py, entrypoints/cli/pilot.py, config/confirmation.py
  - **Done when:** E30 passes; `--phase g1` gives each sheet to L1 and L2 with the rating guide on top and a note column, builds settlement sheets once both have rated, and writes `g1-aliases.md` once settled
  - **Covers:** FR-10, FR-11
- [ ] **T021** — The SEC set: draw about 40 original 2025 10-Ks evenly across SIC divisions with the seed; pin accession numbers and sha256 as a freeze amendment; then Opus writes the SEC questions (T022)
  - **Files:** connectors/corpus/edgar.py, config/secrets.py, config/confirmation.py, config/domains.py, config/sec_filings.json, confirmation_track.py, entrypoints/cli/pilot.py, tests/test_confirmation.py
  - **Done when:** E31 passes; `--phase sec-draw` writes `config/sec_filings.json`; the register pins it; the freeze moves to it with the amendment recorded
  - **Covers:** FR-5, NFR-4
- [ ] **T022** — Opus grading through Claude Code: alias ratings, persona questions, pooled-evidence judgements, each in a fresh headless session (no tools, no MCP, empty folder); every prompt, raw output, model ID and date saved; H1 agreement checks (15 aliases per domain, 20 judged candidates per domain)
  - **Files:** connectors/llm/claude_code.py (new), connectors/corpus/alias_ratings.py, connectors/corpus/sheets.py, confirmation_track.py, config/confirmation.py, tests/test_confirmation.py
  - **Done when:** tests show a session gets only its stated inputs and every output is saved; `--phase g1` runs Opus on each sheet and checks H1's 15 ratings; questions are frozen with hashes before any judging; pooled evidence is judged for EnterpriseRAG-Bench 20M (the other blind sets are labelled under 007-deferred-blind-domains)
  - **Covers:** FR-7, FR-11, NFR-5
- [ ] **T013** — G1: ingest and index every domain on one L4 spot VM; alias precision sheets reviewed. Indexing runs on the frozen code; no retrieval result is read or kept until G1 passes on the re-rated sheets (T019)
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
  - **Done when:** every scored domain has its paraphrase cells and EnterpriseRAG-Bench 20M its blind cells, or the report says why not; the Wikinews, SEC, LegalBench-RAG and SciFact blind sets are in 007-deferred-blind-domains
  - **Covers:** FR-6, FR-7
  - **Waiting on:** T022 (Opus questions and labels); Hemanth (paraphrase review for SciFact and LegalBench-RAG)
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
