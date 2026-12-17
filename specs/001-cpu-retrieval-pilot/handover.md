# Handover — CPU-only context retrieval pilot

**Status:** open

**RFC:** [CPU-only context retrieval decision](../../DECISIONS/RFC-0001-cpu-retrieval-pilot.md)

**Cross-repo handover:** None.

## What this repo changed
The pilot adds `app.py`, the CLI, public corpus, local model, and report connectors, retrieval and scoring logic, test fixtures, source pins, and the locked Python environment. See [CODEMAP.md](../../CODEMAP.md) and [ARCHITECTURE.md](../../ARCHITECTURE.md).

## State: done / in progress / deliberately deferred
The approved laptop run completed. See the [results report](../../runs/pilot/report.md), [scaling chart](../../runs/pilot/retrieval-scaling.png), and [source validation](../../runs/pilot/validation.json). The benchmark took about 12 minutes with the datasets and weights cached. The OrgForge annotation and BM25 freshness probes ran separately.

## Contracts used or provided
The [spec](spec.md) defines the command and evidence requirements. Report artifacts are local files in the selected run directory.

## Known limitations and edge cases
The pilot uses document relevance labels, one seed, and synthetic permission groups. Its report identifies missing teacher and human checks, stage comparisons with limited labels, and the 10M-token tier's lexical-only coverage. An initial appended freshness marker could cross a wordpiece boundary. The controlled repeat put markers first and verified all 37 replacement sources.

## How to run, test and deploy
Run `uv sync --locked`, then `uv run python app.py --output runs/recheck` using a fresh directory. Check report metrics and inspect sample citations. Run `uv run pytest` for the automated checks. This is a local research CLI.

## Ownership and support
**Owner and requester:** Hemanth.

**Implementation:** Codex, on Hemanth's behalf.

**Pilot contact:** Hemanth, through the existing project contact.

## Next action
Use the stage decisions in the report to choose which components to take into the full benchmark.
