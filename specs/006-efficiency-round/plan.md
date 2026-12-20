---
id: 006-efficiency-round
spec: spec.md
spec_version: 7e73b254a29c3ac4154c24f7a04d696c618495e6b8608bd18b9798f5f7200315
created: 2026-12-20
---

# Plan: Efficiency round for the cross-domain default

## 1. Approach
Three small code changes, then one GPU session, one c3 session and the report. They reuse the spec 005 runner, freeze, statistics and report.

- **Alias expansion (FR-1).** `AliasGraph` builds its `CodenameBook` once, lazily on the first `expand` or when the graph is built, and keeps it. The per-query build stays as a private reference used only by the AC-1 test and the FR-3 phase.
- **Batching (FR-2).** `ScaleEncoder.embed` for documents sorts the input by token length, fills batches up to a token budget (`batch × cap` by default, so no batch is larger than today's worst case), embeds, and writes each vector back to its input position. The query path (one query at a time) is unchanged.
- **S7 (FR-7).** `build_systems` adds S7: a suite over S1's plain units with its own dense vectors. Its vectors are reused from S8's saved vectors wherever the unit text is unchanged (units without local alias names), so it adds little embedding.
- **Rule (FR-8).** `decide` maps the rule-2 choice to its title-free version when rule 3 drops titles, and applies rule 1 to that system.
- **Equivalence (FR-3).**
  - Check 1 runs on the laptop: build each domain's graph and compare `expand` with the reference for every frozen question.
  - Check 2 runs in the L4 session: embed a seeded 10K-unit sample per domain with the new encoder and compare with the T013 vectors.
  - Check 3 runs in the c3 session. The latency run (FR-6) writes each system's rankings, and they are compared with the RFC-0006 rankings kept in `~/memondemand-artifacts/overnight-2026-12-20/` (verified by `runs/c3-scores/MANIFEST.sha256`).

  So the c3 run serves FR-3, FR-4, FR-6 and FR-7 at once. A domain that fails a check takes its new scores from the same run.

## 2. Affected modules and files
- `core/retrieval/aliases.py`: the expansion name list kept on the graph (FR-1).
- `connectors/search/scale_models.py`: token-budget, length-bucketed document batching (FR-2).
- `connectors/search/domain_runner.py`: S7 (FR-7).
- `config/confirmation.py`: S7 in the systems; the token budget; the equivalence thresholds (0.9999, 99%, 10K units, a seed).
- `core/retrieval/confirmation.py`: rule 3 as amended (FR-8).
- `connectors/results/equivalence.py` (new): the three checks, pure comparisons over given inputs (no file access, per the conventions). `confirmation_track.py` gains an `equivalence` phase that reads the inputs and writes one record per domain.
- `connectors/results/efficiency_report.py` (new): the FR-9 report.
- `entrypoints/cli/pilot.py`: the `equivalence` and `efficiency-report` phases.
- `tests/test_efficiency.py` (new).

## 3. Data model and migrations
None in a database. New run artifacts:
- `runs/efficiency/equivalence/<domain>.json` holds the three checks' results;
- `runs/efficiency/l4-cost/` holds NQ's and ERB 10M's fresh index records;
- `runs/efficiency/c3/<domain>-<wording>/` holds results and rankings, with rankings kept outside git as before;
- `runs/efficiency/REPORT.md`.

## 4. Interfaces and contracts
No cross-repo contract. Internal:
- `equivalent_expansions(graph, questions) -> (same, total)`
- `vector_agreement(old, new) -> min cosine`
- `context_agreement(old_rankings, new_rankings) -> share identical`
- `decide(...)` keeps its signature and gains S7's average and p95 in its inputs.

## 5. Failure modes and edge cases
User-visible outcomes are spec §7.
- **A unit longer than the token budget** forms its own batch (AC-3).
- **Equal lengths:** sorting is stable, so equal-length units keep their order and runs repeat exactly.
- **Missing rankings:** an RFC-0006 ranking file that is missing or fails the manifest hash makes check 3 fail for that domain, which is then re-scored.
- **Wikinews and SEC** are not scored, so the checks skip them and the report says so.

## 6. Test strategy
- **pytest with hand-made inputs:** expansion equality (AC-1), batching order and agreement with the CPU stub encoder (AC-2, AC-3), the check functions on fixed vectors and rankings (AC-4), and the amended rule on fixed rows (AC-5, AC-6).
- **Mocks only for connectors.**
- **Not automated:** the L4 and c3 sessions; spec §8 covers them.

## 7. Rollout and rollback
Nothing ships. Order:
1. code and tests on the laptop;
2. check 1 on the laptop;
3. freeze move;
4. L4: check 2 and the fresh NQ and ERB 10M cost runs;
5. c3: every scored domain, all seven systems, all wordings;
6. check 3, re-scoring decisions and the report.

Rollback is not needed. The RFC-0006 results stay as they are, and this round's report sits beside them.
