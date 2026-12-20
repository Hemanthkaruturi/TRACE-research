---
id: 005-cross-domain-confirmation
rfc: RFC-0006
title: Cross-domain confirmation of the default retriever
status: approved
created: 2026-12-18
author: karuturihemanth@gmail.com
requested_by: Hemanth
owner: Hemanth
implemented_by: []
support: []
extends: []
depends_on: [004-product-brief-retrieval]
builds_against: []
amends: []
approved_by: [karuturihemanth@gmail.com]
---

# Spec: Cross-domain confirmation of the default retriever

## 1. Problem
This repo's share of RFC-0006 §2: run six frozen systems on six domains and apply a decision rule fixed before any result, so the default retriever is chosen on documents it was never tuned on.

## 2. Users and context
Hemanth reads the report to choose the product default (RFC-0006 §4). For this stage, Claude Opus 5.5 (claude-opus-5-5) writes the blind and SEC questions, judges evidence and rates the alias sheets, each task in a fresh headless Claude Code session with no tools, no MCP servers and an empty working folder, so it never sees the repo, the code or any result; Hemanth (code H1) spot-checks its work. TRACE itself stays open-weights only, and the later real-document pilot stays human. Domains and datasets are those of RFC-0006 §3 row 5, after the licence verdicts in §7.

## 3. User stories
- **US-1**: As Hemanth, I want one report that applies the decision rule as written, so the default is chosen without reinterpretation after the results.
- **US-2**: As Hemanth, I want blind questions written by a model that hasn't seen the documents, with human spot checks, so the questions don't borrow the documents' wording.
- **US-3**: As Hemanth, I want each pooled candidate judged without the judge seeing which system found it, and 20 judgements per domain to check by hand.

## 4. Functional requirements
- **FR-1**: Ingestion. Every dataset MUST pass through the same ingestion path as an uploaded file, with structure-aware splitting (paragraphs, table rows with headers, slides, chat messages, email bodies; no unit over 256 tokens). A new format gets one generic parser, recorded in the run (RFC-0006 §3 row 3); 10-K filings are read as published HTML.
- **FR-2**: Title context. A unit's title is the dataset's title field when it is not empty, else the existing file-name rule; a document ID is never a title.
- **FR-3**: Alias graph. Built at ingestion by the rules of RFC-0006 §4, with no list, knowledge base or LLM. Global aliases expand the query. A local alias adds its full name to the index text of units in its defining document only. An ambiguous alias and a lineage link are never expanded. Every alias keeps its kind, file and span. A defined term X (the "Y") is document-scoped and names the whole capitalised phrase before the parenthesis; it is rejected when that phrase is the tail of a longer one, a description ("a Delaware corporation"), only generic words ("the Company", "Section 8"), or a term the document itself defines. A surname comes only from a person name that is the whole capitalised run (G1 amendment). **Fix round (amended 2026-12-20).** After G1, at most one generic fix round is allowed. It is time-boxed to 60 minutes, designed only from the failing domains' sheets, and recorded as a freeze amendment before any pool or score. Every domain's alias graph is then rebuilt, and fresh sheets drawn with seed 20261220 are rated as in the first round. A domain still below 45 of 50 is recorded as "alias graph fails G1 in <domain>". S8 and S8t are still scored there, the failure counts against rule 2, and there is no second round. The fix round makes these rules:
  - A name suffix (Jr, Sr, II, III, IV) is never a surname.
  - A surname that also appears in lowercase in the same document is rejected.
  - A person name preceded by "of" (past any determiners), or directly following ".", ")" or "]", is taken as the tail of a larger phrase and dropped.
  - A codename's full name keeps a stated group word ("family", "lineup", "line"), and table rows that share a prefix are named "<prefix> family".
  - A name with no capital initial never fits an acronym (a crash fix that changes no result).
- **FR-4**: Systems. Exactly six, the same everywhere:
  - S1: BM25 over unit text alone
  - S1t: S1 with title context
  - S7t: hybrid of BM25 and Qwen3-Embedding-0.6B at 384 dimensions, full precision for documents and queries, with reciprocal rank fusion, title context. Qwen reads at most its 272-token cap of a query, instruction included; BM25 gets the whole query.
  - S8: the hybrid with the alias graph over S1's units, no title context
  - S8t: S7t with the alias graph
  - C1: BM25 over 256-token windows, no title
- **FR-5**: Question sets. Each dataset runs its original questions; a dataset over 500 answerable questions runs a seeded sample of 500, fixed in the run spec. Unanswerable questions (such as MultiHop-RAG's null queries) are excluded from recall. BEIR NQ's corpus is cut to 20M tokens: every evidence passage of its sampled questions plus seeded distractors; the run records the limit and the counts. The SEC set is drawn once: the population is every company's latest original 10-K (form 10-K exactly, no 10-K/A) filed in calendar 2025; about 40 are drawn with the project seed, spread evenly across SIC divisions; each filing's primary document is pinned by accession number and sha256 as a freeze amendment before any result, and F1 writes questions only after the draw. SEC has only blind questions, so it is scored under 007-deferred-blind-domains, not here.
- **FR-6**: Paraphrases. For every dataset except BEIR NQ (real search queries) and ArguAna (whole arguments as queries), paraphrases are generated once for a seeded 40-question sample with the existing pipeline and check, keeping all names, on open-weight models. Opus reviews the SciFact and LegalBench-RAG samples, one fresh session per domain; H1 reviews 15 per domain without seeing Opus's answers, and Opus's reviews stand at 14 of 15 agreement, otherwise H1 reviews that domain; only accepted paraphrases count. EnterpriseRAG-Bench and Aster 7 v2.1 reuse their reviewed paraphrases.
- **FR-7**: Blind questions. Wikinews 40, SEC 30, LegalBench-RAG 30, EnterpriseRAG-Bench 30 and SciFact 20 (150 in all), from three separate Opus sessions per domain (a newcomer, an expert and a manager) given only the domain's description and its titles or company names, never document text; SEC questions come only after the draw. The questions are frozen, with their hashes, before any labelling. Evidence is labelled from a pool built by a program, with no one viewing the system rankings used to build it: the six systems' 8K results plus BM25's top 20 and Qwen's (meaning-only) top 20 over the whole corpus, deduplicated and shuffled with no system names. Each candidate is shown with its document title and location in one format for all. One Opus session per question labels all its candidates relevant, partly relevant or not relevant, with a reason; a question's evidence is its relevant units, and a question with none is unanswerable in pool, excluded from scoring and counted; H1 spot-checks 20 judged candidates per domain. Evidence outside the pool cannot be labelled, and the report says so. Every Opus session runs with no tools and no MCP servers by its command flags; its own recorded tool and MCP lists are checked empty and saved with its model ID, date, prompt and raw output alongside the frozen samples. Scope in this spec: every blind set is written, frozen with its hashes and pooled here, and the EnterpriseRAG-Bench 20M blind questions are labelled and scored here. Labelling and scoring the Wikinews, SEC, LegalBench-RAG and SciFact blind sets moves to 007-deferred-blind-domains, which is deferred and not done.
- **FR-7a**: Spot-check stand-in. For this stage the H1 spot checks of FR-3, FR-6 and FR-7 are made by C1, a separate Claude session, with the pass rules unchanged (aliases and paraphrases 14 of 15, labels 18 of 20; only relevant units are evidence). A sheet that passes stands, and the report says "AI-graded with a same-family cross-check; not human-verified." A sheet that fails is not re-rated by a model: its rows are left out of every final claim and listed as "unverified; pending human rating". Failed at this stage: the SciFact and LegalBench-RAG paraphrase reviews and the EnterpriseRAG-Bench 20M blind labels.
- **FR-8**: Metrics. As RFC-0006 §3 row 8, including distinct files per question and the largest single-file share of the 8K budget, for every system, domain and wording. Latency is reported as p50 and p95 by query length in Qwen tokens (up to 32, 33–128, over 128). The decision uses p95 over queries up to 64 tokens; a p95 over 1 s on longer queries is a warning. The report gives the share of queries per domain longer than the encoder's 272-token cap.
- **FR-9**: Statistics. Paired differences against S1 per domain and wording, 95% bootstrap intervals over 10,000 question resamples, improved and worsened counts, clear losses and warnings, Holm-adjusted wins and an equal-weight cross-domain average (RFC-0006 §4).
- **FR-10**: Decision. The report applies RFC-0006 §4's rule mechanically and states the outcome: S8t default, S7t default with aliases optional, or a named domain needing a generic fix. A domain whose alias graph fails G1 after the one fix round allowed counts as the alias graph failing rule 2, so S8t cannot be the default.
- **FR-11**: Report. Sections in RFC-0006 §2's order, plus the gate records. The warnings list every domain and wording where S7t, the fallback default under rule 2, is below S1, even without a clear loss. Gate records: parser failures per format, units and aliases per domain, and a 50-alias precision sheet per domain. G1's alias check: Opus rates each sheet in a fresh session given only the sheet and the rating guide; Hemanth hand-rates 15 of its aliases, and Opus's ratings stand where it agrees on at least 14 of 15, otherwise Hemanth rates that domain's sheet; a domain passes at 45 of 50 correct (the same share of a shorter sheet). The report gives settled precision by domain and by alias kind (definition, person, short form and the rest).
- **FR-12**: Freeze. A run spec (systems, settings, dataset revisions, question files with hashes, samples, decision rule) is committed before any result. A run whose code or run spec differs from the frozen one is refused, except recorded crash fixes.
- **FR-13**: Licences. Every dataset is in the licence register with source URL, revision and verdict before download; excluded and dropped sets are listed with reasons.

## 5. Non-functional requirements
- **NFR-1**: Queries run on the c3 CPU host; document embedding runs on one L4 GPU; CPU indexing stays supported and tested (constitution 1.1.0).
- **NFR-2**: Spending stays within GCP US$30 and OpenRouter US$10; every VM is deleted after its run.
- **NFR-3**: Every run records its host, weights, environment and dataset revisions.
- **NFR-4**: EDGAR downloads send Hemanth's User-Agent and stay under 10 requests per second; none run before it is set.
- **NFR-5**: No key, person's name or contact address appears in run files or logs; Hemanth's checks are recorded as H1.

## 6. Acceptance criteria
- **AC-1**: Given a dataset whose documents have no title field, when it is ingested, then no unit's index text starts with a document ID. (FR-2)
- **AC-2**: Given hand-made texts with each alias pattern, when the graph is built, then each expected alias appears with its kind and span; "the Company" from one contract never reaches another contract's units; a surname shared by two people is not expanded. (FR-3)
- **AC-3**: Given the same corpus, S1's index text equals the unit text and S1t's starts with the title. (FR-4)
- **AC-4**: Given per-question results with a known clear loss in one domain, the report's decision is "named domain needs a fix", whatever the average. (FR-9, FR-10)
- **AC-5**: Given a run spec changed after freezing, the runner refuses the run. (FR-12)
- **AC-6**: Given a blind question, the candidates sent for judging carry no system names and no other question's text, and the writing sessions received no document text. (FR-7)
- **AC-7**: Every report has the crowding diagnostics for every system, domain and wording. (FR-8)
- **AC-8**: Given a document with paragraphs, a table and a 600-token paragraph, units follow the paragraphs and rows, and none exceeds 256 tokens. (FR-1)
- **AC-9**: Given the same seed, the 500-question sample and the 40-question paraphrase sample are identical across runs, and unanswerable questions are not scored for recall. (FR-5, FR-6)
- **AC-10**: Given a paraphrase marked rejected in review, it is absent from every decision table. (FR-6)
- **AC-11**: The report's sections appear in RFC-0006 §2's order, followed by the gate records. (FR-11)
- **AC-12**: Given a dataset with no licence entry or revision, its loader refuses before any download. (FR-13)

## 7. Failure behaviour
A parse failure is counted per format and file, never silently skipped; over 1% for a format stops G1. A dataset missing its licence entry or revision is refused before download. A run that would pass a cap stops and reports spend so far. A crash fix after freezing is recorded with its reason and rerun on every domain.

## 8. Manual test
1. `uv run pytest` passes, including AC-1 to AC-12.
2. Index SciFact and ArguAna on one L4 GPU, then run the systems with queries on the CPU, reusing those vectors; check S1 and S1t index text by hand on 3 units.
3. Open one domain's alias sheet and blind labelling sheet; confirm spans and no system names.
4. Change one setting in the frozen run spec and confirm the runner refuses.

## 9. Out of scope
As RFC-0006 §9.

## Changes
- 2026-12-19: Latency is judged on queries up to 64 tokens and reported by query length, following RFC-0006's amended rule (FR-8). The manual test's dry run indexes on the GPU and queries on the CPU, as constitution 1.1.0 allows. Role codes replace names in §2 (Hemanth)
- 2026-12-19: Query encoding is full precision and int8 is dropped. The 272-token encoder cap is part of the frozen configuration; BM25 keeps the whole query; the report gives the share of queries the cap cuts per domain (FR-4, FR-8) (Hemanth)
- 2026-12-19: S8 (the hybrid with the alias graph and no title context) is a sixth system; title context stays only if neither S1t against S1 nor S8t against S8 shows a clear loss (RFC-0006 §4 rule 3). The report flags S7t below S1 in any domain (FR-4, FR-10, FR-11) (Hemanth)
- 2026-12-19: BEIR NQ's corpus is a seeded 20M-token subsample that keeps every evidence passage of the sampled questions (FR-5) (Hemanth)
- 2026-12-19: G1 amendment to FR-3: defined terms take the whole name phrase and reject descriptions, generic names and the document's own terms; surnames need the whole person name (E29). Fresh alias sheets with a new seed are re-rated; no retrieval result is scored before G1 passes (Hemanth)
- 2026-12-19: G1 rating rule (FR-11) and its effect on the decision (FR-10): L1 and L2 rate alone, then settle; 45 of 50 per domain; precision by domain and alias kind; one more generic fix round if a domain fails, designed on the sheets only and checked on a fresh seed; a domain still failing records the alias graph as failing G1 there, which fails rule 2 (E30) (Hemanth)
- 2026-12-19: The SEC set: every company's latest original 10-K filed in 2025, about 40 drawn with the seed evenly across SIC divisions, pinned by accession and sha256 as a freeze amendment; F1 writes after the draw; the filings are embedded in the post-G1 L4 session (FR-5, E31) (Hemanth)
- 2026-12-19: Claude Opus 5.5 through Claude Code replaces the human raters and question writers for the cross-domain stage: alias ratings with Hemanth's 15-alias agreement check, blind questions from three persona sessions without document text, frozen before labelling, and pooled evidence judged by Opus with 20 spot checks per domain; sessions isolated from the repo and results; everything saved (FR-7, FR-11, NFR-5, AC-6) (Hemanth)
- 2026-12-19: Opus grading details: isolation enforced by the command flags and checked from each session's own record; pools add Qwen's top 20 and are built unseen; one candidate format with title and location; one session per question; Opus reviews the SciFact and LegalBench-RAG paraphrases with H1's 15-item check (FR-6, FR-7, E32) (Hemanth)
- 2026-12-20: FR-3 records the one G1 fix round and its rules, run autonomously overnight; approved by H1.
- 2026-12-20: Overnight grading details (Hemanth's brief): blind questions per domain Wikinews 40, SEC 30, LegalBench-RAG 30, EnterpriseRAG-Bench 30, SciFact 20 (150), split across the three personas, frozen with hashes before any pool; labels are relevant, partly relevant or not relevant with a reason, a question's evidence is its relevant units, and a question with none in its pool is unanswerable in pool, excluded from scoring and counted; G1 adds a second Opus pass in shuffled order, disagreements settle as no and the agreement is reported; a fix round draws fresh sheets with seed 20261220; H1 checks follow the run (aliases and paraphrases 14 of 15, labels 18 of 20), and every result is provisional until they pass (FR-6, FR-7, FR-11) (Hemanth)
- 2026-12-20: Amended by 006-efficiency-round (RFC-0007): rule 3 names the title-free version of rule 2's choice when titles are dropped, and S7 is a seventh system (Hemanth)
- 2026-12-20: Wikinews, SEC and the remaining blind questions (LegalBench-RAG, SciFact) move to 007-deferred-blind-domains, deferred and not done; their questions stay frozen and their pools kept. This spec closes on the domains it scored once the H1 checks are in (FR-5, FR-7) (Hemanth)
- 2026-12-20: The H1 spot checks are made by C1, a separate Claude session, for this stage (FR-7a). The 8 alias sheets passed and stand as AI-graded with a same-family cross-check, not human-verified. The SciFact and LegalBench-RAG paraphrase sheets and the EnterpriseRAG-Bench 20M label sheet failed; their rows are excluded from the final claims and listed as unverified, pending human rating, with no model re-rating. C1 did not have spec 003's paraphrase criteria and counted partly relevant candidates as evidence; the pre-registered rules are unchanged (Hemanth)
