---
id: 003-retrieval-fixes-and-paraphrase
spec: spec.md
spec_version: 32cda95bf927ec344c9c2ad0610e57615c82161ce3120dc00e53cabb1b01b076
created: 2026-12-18
---

# Plan: Retrieval fixes, flat learned ranking and paraphrased questions

## 1. Approach
- **Overlap (FR-1, FR-5).** A pure function in core lowercases text and drops stop words and words under three characters. It then returns the question's content words that also occur in its gold documents' titles and bodies, and the shared fraction. Tercile cut points come from the original holdout questions and are stored with the results, so paraphrased questions are binned on the same scale.
- **Paraphrase stage (FR-1, NFR-1):**
  - The rewriter is Qwen3.5-35B-A3B (Apache-2.0) and the checker is DeepSeek-V4-Flash (MIT). Both are reached through the existing capped OpenRouter client, with provider `deepinfra/fp8` pinned, fallbacks off, temperature 0 and reasoning disabled.
  - A new `SpendCap` of US$2 is shared by both models.
  - The rewriter receives the question and the shared-word list, never document text.
  - The checker receives the original question, the rewrite and the gold answer, and answers SAME or DIFFERENT with one reason.
  - The 40 review rows are a seeded sample, written to a separate file with an empty decision column.
- **Stricter paraphrase rules (FR-1, RFC-0003 §3 row 8):**
  - Protected terms are the original's tokens that contain a digit, a hyphen or an underscore, or that are capitalised other than as the first word, ignoring single letters. Examples: "Responses", "v3", "mini-bundle", "2025-02-10".
  - The rewriter is told to keep them verbatim, and they are excluded from the avoid list and from the reuse measure.
  - Reuse is the share of the rewrite's content words, protected terms aside, that occur in the original. At 0.25 or more the rewrite is rejected as `too_close` before the checker is called. On Hemanth's 40 decisions, his three too-close rejects score 0.42, 0.33 and 0.29, and his accepts score at most 0.21.
  - The rewriter avoids every content word of the original except protected terms, a superset of the shared words.
  - A rejected rewrite gets up to two more attempts, each shown the rejected rewrite and its reason.
  - The checker prompt names the rejection rules, with Hemanth's examples, and asks for DIFFERENT when any applies.
  - The checker (DeepSeek-V4-Flash) runs with reasoning enabled. On Hemanth's 40 decisions:
    - Without reasoning, it caught 0 of his 14 meaning-change rejects.
    - With reasoning, it caught all 14. Together with the reuse rule, that is all 17 of 17.
    - It also rejected 11 of his 23 accepts, which costs yield but not quality.
  - A mechanical check that every protected term survives was tried and dropped: it would have rejected 17 of Hemanth's 23 accepts, because valid paraphrases rephrase terms such as "p95" or "before".
  - The run writes to a new directory. The first run stays as the superseded record, with Hemanth's decisions in `review-decisions.jsonl`.
- **Reference stage (FR-2, FR-4, FR-6):**
  - The stage loads tier membership from the baseline run's `tiers.json`, so documents and units are rebuilt from the same IDs, and loads cohorts from the baseline's `splits.json`.
  - Fields are taken from the baseline's `routing-cards.jsonl`. Gist and entity entries are ignored, and no gist server is started.
  - Dense indexes are built for bge-micro and Qwen3-Embedding-0.6B. Granite is not built.
  - Routing cards with fields only use bge-micro to bound the build.
  - Every variant is evaluated with the existing per-question evaluator on the original holdout and on the rewrites that passed the check. Rewrites keep the original question IDs and gold labels, so pairing is by ID.
- **Reranker (FR-2, FR-6):**
  - Corrected setting: from the best hybrid ranking, take the first unit of each document in rank order, up to 20 documents, and score each with the query at a 320-token cap. That fits a 256-token passage, its title and a typical query.
  - The RFC-0002 setting (top 50 units at its profiled cap) runs alongside it unchanged.
  - The FR-6 rule compares the corrected reranker with its input ranking: a gain of at least 3 nDCG@10 points and under 60 ms added p95.
- **Flat ranker (FR-3, NFR-3):**
  - Candidates are BM25's top 100 units, with these features:
    - the BM25 score
    - the bge-micro cosine
    - query–unit word overlap
    - the count of query words in the document's card fields
    - the source type as a LightGBM categorical
    - the document's latest extracted date in days before the tier's newest date, or missing
  - Dates come from the existing annotation date extractor applied to the document body.
  - Training uses only the labelled development questions; the hyperparameters are those of `Promotion`.
- **Dense passage probe (FR-7):**
  - On 10M only, the tier documents are unitized again at 128, 256 and 384 tokens, with the title-and-source prefix the unitizer already supports for fields cards.
  - A bge-micro encoder is opened per probe with its truncation cap at its full 512 tokens. A 48-token allowance still cut 3–10 passages per probe on 1,500 real 10M documents, because of long titles.
  - Each probe is a dense-only variant evaluated on the original questions. No BM25, no reuse cache, and no effect on the winner choice.
- **Reporting (FR-5, FR-6):** the existing scale report is extended with an overlap-third slice and a paraphrased-minus-original paired difference per variant. Bootstrap, audits, resources and provenance reuse the RFC-0002 code.

## 2. Affected modules and files
| Role | Location | Responsibility |
| --- | --- | --- |
| Wiring | `main.py`, `entrypoints/cli/pilot.py` | Add `paraphrase` and `fixes` phases and their options. (FR-1, FR-2) |
| Config | `config/paraphrase.py` | Rewriter and checker routes, US$2 cap, review sample size. (FR-1, NFR-1) |
| Core | `core/retrieval/overlap.py`, `core/retrieval/scale.py` | Content words, shared fraction, tercile cuts and slices; paired differences across question sets. (FR-1, FR-5) |
| LLM connector | `connectors/llm/paraphrase_run.py` | Prompts, rewrite and check calls, records and the review sample. (FR-1) |
| Search connectors | `connectors/search/fixes_reference.py`, `connectors/search/flat_ranker.py`, `connectors/search/scale_models.py` | Variant suite, best-passage reranking, flat LambdaMART features. (FR-2, FR-3, FR-4) |
| Results | `connectors/results/scale_report.py` | Overlap and paraphrase tables, reranker rule. (FR-5, FR-6) |
| Tests and docs | `tests/test_fixes.py`, `ARCHITECTURE.md`, `CODEMAP.md` | Fixtures and documentation. |

## 3. Data model and migrations
- `paraphrases.jsonl` holds one row per question with these fields:
  - id
  - original text
  - shared words
  - rewrite
  - verdict and reason
  - overlap before and after
  - model, provider and cost
- `review-sample.jsonl` holds 40 rows with an empty `decision` field.
- The results JSON adds `question_set` (original or paraphrased) and an `overlap_third` per query, plus top-level `overlap_cuts`, `baseline_run` and `field_source`.
- No migrations.

## 4. Interfaces and contracts
- `app.py --benchmark scale --phase paraphrase --baseline <RFC-0002 run dir> --output <dir>` reads the baseline's splits and the pinned question and document tables.
- `app.py --benchmark scale --phase fixes --baseline <RFC-0002 run dir> --paraphrases <dir>/paraphrases.jsonl --output <dir>` runs the 10M and 20M suite.
- Both phases refuse an existing output directory, as in RFC-0002.

## 5. Failure modes and edge cases
The outcomes are given in spec §7; the mechanisms are:
- **Checker answer:** anything not starting with SAME or DIFFERENT counts as a failed check.
- **Malformed or empty rewrite:** recorded as a failure, with no retry.
- **Cap reached:** `SpendCapError` stops the stage after flushing the rows written so far.
- **Missing baseline file or tier ID:** fails before any model loads.
- **Failed variant:** its exception is caught at the variant boundary, written as a failed cell with its type and message, and the next variant runs.

## 6. Test strategy
- pytest fixtures cover:
  - overlap words and cut points
  - a mocked OpenRouter transport for rewrite, check, cap stop and key absence
  - best-passage selection from a ranked list with repeated documents
  - flat-ranker feature columns and the guarantee that only development labels train it
  - paired differences by question ID
- The paraphrase quality review and the reference run are manual (spec §8).

## 7. Rollout and rollback
- Commit locally and bundle the commit to the reference VM.
- After the RFC-0002 20M run has finished and been copied off, restart `memondemand-ref-cpu` instead of creating a new host.
- Run the paraphrase phase on the laptop first, then copy its output to the VM.
- Run the fixes phase detached, with a power-off on completion and a backstop timer sized to the US$20 cap.
- Copy the results back and delete the VM and its disk.
- Rollback is deleting the run directories; no production state changes.

## Review subset (FR-8)
- A `review` phase of `--benchmark scale` reads a finished fixes run (`--fixes-run`) and Hemanth's decisions file (`--review`). It writes a new output folder with the run's `results.json`, extended with `reviewed_paraphrases`, and a rewritten `report.md`. Retrieval is not rerun.
- A pure function in `core/retrieval/scale.py` takes the paraphrased rows and keeps the accepted IDs. For each tier and variant it returns recall at 8K and nDCG@10 with intervals, and paired differences against the original wording and against BM25 on the same IDs. It returns the same for the unreviewed rest, with rejected IDs excluded from both.
- `connectors/results/scale_report.py` renders an "Accepted in review" table and an "Unreviewed" table after the paraphrase differences.
