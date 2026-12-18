---
id: 002-retrieval-benchmark-scale
spec: spec.md
spec_version: 1ae36c43eb89b62c95fccf621760c941c5a24d092f635554117afdb9602d42aa
created: 2026-12-17
---

# Plan: Context retrieval benchmark at scale

## 1. Approach
- Import the pilot split as a manifest and join it by question ID to the pinned question Parquet. Derive the reference teacher panel deterministically by question category and evidence count. Stream the pinned document Parquet to verify all labeled IDs and retain those documents in the nested tiers. Use the same tokenizer for corpus sizes across encoders. Save the partition and keep unseen questions out of laptop scoring. (FR-1, FR-2, FR-3)
- Profile the existing cross-encoder on BM25-derived development candidate lists. Reuse its pinned graph and tokenizer. Time literal tokenization, per-batch padding and tensor creation, and inference. Compare original batching and cap with length sorting, different intra-op threads, and shorter input limits. Retain source IDs and identical candidates through profiling. Use the same source units for BM25 and the licensed BGE, IBM Granite, and Qwen dense comparisons. (FR-3, FR-5)
- Build separate routing representations keyed to source units. Use extracted fields, gists from a pinned small model, and revisioned alias mappings. Preserve the unit index, cluster the card representations, and fuse permitted card promotions with flat candidates. Train promotion exclusively on exposed labels. Keep source evidence separate from generated text. (FR-4, NFR-1, NFR-2)
- Use versioned text, email, and PDF fixtures with exact reference strings. Evaluate dates against body-visible and record annotations. Use local GLiNER2 and a separately labeled alias set. Generate OrgForge diagnostic questions from structured events and verify their source IDs against the released corpus. Publish templates and identify generated evidence labels separately from the official questions. (FR-6)
- Run the teacher through OpenRouter by default, using a pinned provider with fallbacks disabled, temperature 0, and the provider and model reported in each response. Read the key from `OPENROUTER_API_KEY` in `config/`. Before each request, add the worst-case cost (prompt tokens plus the output limit, at the published price) to the running total from reported usage. Stop if the result would exceed US$10. The loopback GPU path remains available. Use a pinned checkpoint, recorded runtime configuration, and fixed candidate panel exported from the CPU run. The teacher returns source IDs from that candidate packet. Score its results with the same panel and retain invalid output counts. Do not use the teacher outputs for holdout tuning. (FR-7, NFR-1, NFR-2)
- Calculate seeded percentile bootstrap intervals from per-query observations. Pair the observations by query ID before computing differences. Record a clean code commit, model provenance, process CPU time, elapsed time, peak memory, and rate card with the run. (FR-8)

## 2. Affected modules and files
| Role | Location | Responsibility |
| --- | --- | --- |
| Wiring and entry point | `app.py`, `main.py`, `entrypoints/cli/pilot.py` | Dispatch phases and assemble benchmark adapters. (FR-1) |
| Config | `config/scale_sources.py` | Pin model releases, seed, and input settings. (FR-2, FR-5, FR-8) |
| Core | `core/retrieval/scale.py`, `core/retrieval/annotations.py` | Partition, sample, audit, score, and derive diagnostic labels. (FR-2, FR-3, FR-4, FR-6, FR-8) |
| Search and corpus connectors | `connectors/search/`, `connectors/corpus/` | ONNX profiling, embedding, ranking, parsing, and licensed input handling. (FR-3, FR-4, FR-5, FR-6) |
| Model connectors | `connectors/llm/` | Self-managed loopback gist and teacher calls, and the capped OpenRouter teacher client. (FR-4, FR-7) |
| Result connector | `connectors/results/scale_report.py` | Versioned manifests, reports, evidence audit, and comparison rows. (FR-1, FR-8) |
| Tests and workflow | `tests/`, `ARCHITECTURE.md`, `AGENTS.md`, `CODEMAP.md`, `uv.lock` | Lock and verify the environment, document commands, and support deterministic fixtures. (FR-1, FR-8) |

## 3. Data model and migrations
Record source and occurrence IDs, original evidence offsets, version hash, cohort and category, per-query scores, latency samples, and candidate provenance. Store cards and evidence units as separate records. Store model evidence and source snapshots by revision, with distinct output directories behind each phase. No data migration is required. (FR-1, FR-2, FR-4, FR-8)

## 4. Interfaces and contracts
The scale CLI accepts a phase, a pilot split path, and a fresh output path. The reference CPU phase writes a teacher panel with query IDs and cited candidate evidence. The offline teacher phase reads that file and calls OpenRouter, or a loopback model endpoint on a supplied GPU host. It records versioned annotations and, for OpenRouter, the provider, model and cost. The laptop phase runs without a teacher endpoint. `--gist-parallel N` sends N concurrent gist requests to a llama-server started with `--parallel N` and N × 4096 context. Each card's build time includes an equal share of its chunk's gist time. (FR-1, FR-7)

## 5. Failure modes and edge cases
Reject overlap, unknown cohort IDs, unmatched model revisions, and unbound source hashes early. Keep gold-unlabeled and lost-source counts distinct. Write phase-level checkpoints and use temporary files for replacements. Exit with an actionable diagnostic when the reference configuration is unavailable. Emit blocked cells rather than successful zero measurements. (FR-1, FR-2, FR-4, FR-5, FR-7)

## 6. Test strategy
Use pytest with small licensed fixtures for provenance, disjoint membership, date extraction, alias resolution, padding equivalence, and paired resampling. Run the pinned corpus and CPU profiles on the laptop. Use separate real-host acceptance checks for reference performance and the teacher comparison. (FR-1–FR-8)

## 7. Rollout and rollback
Create local commits for the baseline and scored follow-up code and record both revisions. Install with `uv sync --locked`. Run the laptop command in spec §8. On the supplied CPU use `uv run python app.py --benchmark scale --phase reference --pilot-splits runs/pilot/splits.json --output runs/scale-reference`. For the teacher use `uv run python app.py --benchmark scale --phase teacher --teacher openrouter --panel runs/scale-reference/teacher-panel.jsonl --output runs/scale-teacher`, or the loopback form on a supplied GPU. Copy the pinned pilot split and teacher panel to the respective supplied hosts. Run all phases into fresh directories. (FR-1, FR-7, FR-8)

## Teacher amendment (2026-12-18, FR-7)
- `teacher-pools` phase (laptop, CPU): rebuild the 10M BM25 index from the baseline run's units, rank every kept labelled holdout question, and write one row per question with BM25's top 24 documents, each shown by its best-scoring 256-token unit, and BM25's per-query scores on that order (recall@20, nDCG@10).
- `teacher` phase reads those rows with the existing panel scorer and cap; the comparison is teacher minus BM25 on the same pool, paired by question ID. Each teacher's record keeps the pinned revision, route, `deepinfra/fp8` pin, reported provider and quantization, and cumulative spend.
- Gold documents outside BM25's top 24 stay counted as misses for both, so the comparison measures reordering only. The teacher is asked to order every candidate; any it leaves out follow its order in BM25's order, and the count it named is recorded. OpenRouter rate limits (429) and dropped or stalled connections are waited out with backoff; a request still failing after the last wait stops the stage. `--reuse-answers` reuses error-free whole-pool answers from an interrupted run of the same pool, marked with their source, so a restart does not pay for them twice.
