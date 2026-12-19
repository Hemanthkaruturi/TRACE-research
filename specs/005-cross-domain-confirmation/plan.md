---
id: 005-cross-domain-confirmation
spec: spec.md
spec_version: ea78eeb6ed2ce731ef49662a9aa6cfb641901e62bbb38c4b6e41fc9d6ae6148d
created: 2026-12-18
---

# Plan: Cross-domain confirmation of the default retriever

## 1. Approach
Reuse the RFC-0004 product track wherever it already does the job: the parsers, `unitize` with a frame, the scorer's budget packing, the hybrid S7/S8 code, the paraphrase pipeline and the run environment record. New code covers only what the spec adds:
- dataset loaders that turn each source into `Document`s and package-style questions (FR-1, FR-5);
- the generalised alias graph (FR-3);
- the confirmation statistics and decision rule (FR-9, FR-10);
- the freeze check (FR-12);
- the blind-question and review sheets (FR-6, FR-7);
- the report (FR-11).

Every dataset ends as the same shape: documents with an id, a title (possibly empty), blocks from a parser, and questions with gold evidence as (document, span or passage) pairs. The scorer then treats all domains alike.

Work runs in three stages that match the gates:
- **Build** on the laptop: everything testable with hand-made inputs and small slices (SciFact, ArguAna).
- **G0:** register revisions, draw samples, commit the run spec and record the freeze commit.
- **Runs:** index on an L4 spot VM (NFR-1), copy vectors back, and query on a c3 host.

## 2. Affected modules and files
- `config/sources.py`: `Release` gains an optional source URL and a sha256 for files with no git revision (the LegalBench-RAG archive, EDGAR filings, the Wikinews dump). Register entries go in a new `config/domains.py`: the usable, dropped and pending datasets from RFC-0006 §7, with URL, revision and verdict (FR-13).
- `config/confirmation.py` (new): the frozen run spec as data:
  - the six systems;
  - budgets 2K and 8K;
  - the seed;
  - sample sizes 500 and 40;
  - resamples 10,000;
  - the decision thresholds (300 ms, $0.05 per 1M tokens, −2 points).
- `connectors/corpus/domain_sources.py` (new): loaders for BEIR (NQ, SciFact, ArguAna), LegalBench-RAG (CUAD, ContractNLI, MAUD), MultiHop-RAG or Wikinews, EDGAR 10-K filings, and adapters for EnterpriseRAG-Bench and Aster 7 v2.1. Each refuses before download without a register entry (FR-13). It is split into one file per source family if it grows past the size limit.
- `connectors/corpus/web_text.py` (new): an HTML reader for filings (headings, paragraphs, table rows with headers) with the standard library's `html.parser`, and a plain-text reader that splits by blank lines, both returning the `Block`s that `product_package.py` returns (FR-1). It is new because `product_package.py` is near the size limit.
- `core/retrieval/context.py`: `readable_title` takes the dataset title when it is not empty, and returns "" instead of an ID (FR-2). A no-title frame serves S1 and C1 (FR-4).
- `core/retrieval/aliases.py` (new): the six patterns of RFC-0006 §4, with global and local scope, the ambiguity and lineage rules, and the kind, file and span of every alias (FR-3). Codename statements reuse `codenames.py`; S6 on Aster stays reproducible.
- `core/retrieval/confirmation.py` (new):
  - paired differences and bootstrap intervals with 10,000 resamples (reusing `scale.interval`);
  - one-sided bootstrap p-values and Holm;
  - clear loss and warning;
  - the equal-weight domain average;
  - the decision rule.

  It does no file or network access (FR-9, FR-10).
- `core/retrieval/product_brief.py`: crowding diagnostics per question, namely distinct files and the largest single-file share of the budget (FR-8).
- `connectors/search/domain_runner.py` (new): the six systems over one domain. S8 embeds S1's units, so a domain's units are embedded twice (with and without titles). It indexes with `ScaleEncoder(device="cuda")` on the GPU host and `device="cpu"` elsewhere, and saves vectors as `.npy` with their unit-text hashes, so the c3 run reuses them. It also records each question's latency and query length in Qwen tokens, and the run environment (FR-4, FR-8, NFR-1, NFR-3). Documents and queries are encoded at full precision; the run records the share of queries longer than the encoder's 272-token cap.
- `connectors/corpus/sheets.py` (new):
  - a blind-question form per domain;
  - labelling sheets, shuffled, with no system names, the pool as FR-7 says;
  - the paraphrase review sheet;
  - the 50-alias precision sheet.

  All are CSV with role codes only (FR-6, FR-7, NFR-5).
- `connectors/results/confirmation_report.py` (new): the report in the spec's order (FR-11).
- `connectors/results/freeze.py` (new): the freeze check (FR-12).
- `entrypoints/cli/pilot.py`, `main.py`: `--benchmark confirmation` with phases `register`, `ingest`, `index`, `run`, `sheets`, `report`.
- `tests/test_confirmation.py` (new): the evals.

## 3. Data model and migrations
None in a database. These run artifacts are added:
- `runs/<name>/domains/<domain>/units.jsonl`, `aliases.jsonl` and `vectors-<hash>.npy`;
- `results.json` with per-question scores, crowding diagnostics and environment;
- sheets as CSV;
- `config/frozen.json` and `config/questions/` (committed at G0, written by `--phase freeze`): the code commit, the settings, each domain's question sample with its hash, what is still pending, and recorded crash fixes, each with a commit and reason. A domain run whose loaded questions differ from its frozen sample is refused.

## 4. Interfaces and contracts
No cross-repo contract. Internal shapes:
- **Loaders:** `load(entry, cache) -> Domain(documents, blocks, questions, kind)`.
- **Aliases:** `alias_graph(documents, blocks) -> AliasGraph`, with `expand(query)` for global aliases and `index_text(unit)` for local ones.
- **Decision:** `decide(rows) -> Decision(outcome, reasons)`.

## 5. Failure modes and edge cases
User-visible outcomes are spec §7.
- **Parser exceptions** on one file are caught at the loader's per-file loop with the file and format recorded. They count against G1 and never end the run.
- **Gold evidence** whose span cannot be found in the parsed text is counted per dataset, and the question is excluded from scoring with its reason. More than 1% for a dataset fails G1.
- **EDGAR responses of 403 or 429** back off for 10 minutes; the run stops after three in a row (NFR-4).
- **Spend:** the GPU host runs under a shutdown timer sized to the cap, and OpenRouter spend is checked before each paraphrase batch (NFR-2).
- **Vector reuse:** a vector file is reused only if its unit-text hash matches; otherwise that domain is re-indexed.

## 6. Test strategy
- **pytest with hand-made inputs** for the title rule, splitting, the HTML reader, the alias patterns and scopes, the statistics and decision rule with fixed per-question numbers, the freeze check, sheets and the report order.
- **Mocks only for connectors:** downloads are mocked with local files; no test calls the network.
- **One small end-to-end test** runs the six systems on a 30-document fixture with the CPU encoder stub used in existing tests.
- **Not automated:** the human reviews (paraphrases, the 50-alias precision sheet, blind labelling) and the GPU host. These are spec §8 and the gate records.

## 7. Rollout and rollback
Nothing ships to users: the outcome is a report and a decision. Order:
1. build and test on the laptop;
2. G0 (needs Hemanth's names, the EDGAR User-Agent and the MultiHop-RAG legal answer);
3. GPU indexing;
4. main runs on c3;
5. sheets out to people;
6. confirmation runs;
7. report.

Rollback is deleting the run folders; the code adds new modules and leaves spec 004's paths unchanged, except the title rule and the HTML and plain-text readers, which are covered by spec 004's tests.
