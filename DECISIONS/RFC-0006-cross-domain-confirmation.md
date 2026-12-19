---
id: RFC-0006
title: Cross-domain confirmation of the default retriever
status: approved
classification: internal
signoffs_required: 1
approvers: [Hemanth]
requested_by: Hemanth
request_source: "Cross-domain confirmation plan for the default retriever" (Hemanth, 2026-12-18) and the review of it
owner: Hemanth
supersedes: [RFC-0005]
related_rfcs: [RFC-0003, RFC-0004, RFC-0005]
author: karuturihemanth@gmail.com
created: 2026-12-18
approved_by: [karuturihemanth@gmail.com]
---

# RFC-0006 — Cross-domain confirmation of the default retriever

## 1. Summary
Test whether one frozen retriever configuration, S8 with title context, beats BM25 on documents it was never tuned on. The product promise is "upload your documents, connect to our MCP server, get accurate context fast and cheap", so the default has to hold on unseen documents.

The test runs six systems, unchanged, across six domains:
- company documents
- news
- legal contracts
- finance filings
- general knowledge
- specialist text

Each domain is run with its original questions, reviewed paraphrases and blind questions. A decision rule is fixed and committed before any result. It decides two things:
- whether S8 with title context becomes the product default;
- whether the alias graph, generalised here to people, organisations, products, projects and defined terms, stays on by default or becomes an option.

The method is Hemanth's plan "Cross-domain confirmation plan for the default retriever", with the corrections agreed in §3.

## 2. The need
**User scenario:** Hemanth must choose the product's default retriever. Every result so far comes from company documents: EnterpriseRAG-Bench, and the Aster 7 package written by one author. About twenty variants have been compared on the same 59 Aster 7 questions, so some apparent wins are chance. A customer's documents will be contracts, filings, news, papers and wiki pages the system has never seen.

**Done means:** a report in the plan's order:
1. the decision, per the rule, in one paragraph;
2. one table, with domains as rows and S1t, S7t, S8, S8t and C1 as paired differences against S1 on recall at 8K, with intervals, for original, paraphrased and blind questions;
3. the alias graph per domain: aliases found, sampled precision, and S8t against S7t; and title context on S8, as S8t against S8;
4. cost, latency and crowding per system and domain: indexing USD per 1M tokens, p50 and p95 by query length (up to 32, 33–128 and over 128 tokens), index size, distinct files per question, and the largest share of the 8K budget taken by one file;
5. a failure analysis for S1 and S8t per domain;
6. citation-validity and access-control checks;
7. every warning, listed even when the decision passes.

## 3. Interview record
| # | Question | Answer | Effect |
| --- | --- | --- | --- |
| 1 | Which configuration is under test? | S8 with title context: structure-aware splitting, the readable title on every unit, the alias graph, BM25 with alias expansion, Qwen3-Embedding-0.6B at 384 dimensions, reciprocal rank fusion, packing into the token budget with citations. No LLM at query time. | Confirmed (Hemanth, 2026-12-18) |
| 2 | What stays out of the default? | Heading-path context, the cross-encoder reranker, routing cards and the hierarchy, acronym expansion, flat LambdaMART and the product-match feature. Any can return later with a fresh test. | Confirmed |
| 3 | Is anything tuned per domain? | No. Splitting rules, fusion weights, model, dimensions, budget and alias rules are frozen. A missing parser for a new format is written once, generically, and recorded. | Confirmed |
| 4 | Which systems run? | Six in every domain: S1 BM25, S1t BM25 with title context, S7t hybrid Qwen3 with title context, S8 the hybrid with the alias graph and no title context (over S1's units), S8t S7t with the alias graph, and C1 BM25 with 256-token windows. No other systems. S8 was added before the freeze (Hemanth, 2026-12-19). | Confirmed (Hemanth, 2026-12-18; S8 added 2026-12-19) |
| 5 | Which datasets? | EnterpriseRAG-Bench (10M and 20M) and Aster 7 v2.1; MultiHop-RAG; LegalBench-RAG; an in-house set on SEC 10-K filings; BEIR NQ; and BEIR SciFact, NFCorpus, FiQA, ArguAna and TREC-COVID. Each passes the licence gate first; anything non-commercial is excluded and anything unclear is escalated. FinanceBench, MS MARCO, TREC-NEWS, Robust04, BioASQ and HERB are excluded. After the licence check: PrivacyQA, NFCorpus, FiQA and TREC-COVID are dropped. The news domain is English Wikinews with blind questions only; MultiHop-RAG becomes an optional extra if legal clears it, and does not block G0 (Hemanth, 2026-12-19). | Confirmed (Hemanth, 2026-12-18); verdicts in §7 |
| 6 | Which wordings? | Original questions everywhere. Paraphrases where questions copy document wording, generated once with the existing pipeline and its tightened check, keeping all names; a 40-question sample per domain is reviewed, and only accepted paraphrases count. Target: at most 4 rejects in 40. For SciFact and LegalBench-RAG, Claude Opus 5.5 reviews them in a fresh session; Hemanth checks 15 per domain, and Opus's reviews stand at 14 of 15 agreement, otherwise Hemanth reviews that domain. | Confirmed; amended 2026-12-19: Opus reviews with Hemanth's check |
| 7 | Blind questions? | Per domain, 20–30 questions written by a model that hasn't seen the documents, with human spot checks: three separate Claude Opus 5.5 sessions (a newcomer, an expert and a manager) given only the domain's description and its titles or company names, never document text. The questions are frozen before any labelling. At least 150 across the domains. | Confirmed; amended 2026-12-19 (Hemanth): Opus replaces the human writers for the cross-domain stage |
| 8 | Which metrics? | Primary: recall at an 8,000-token budget. Secondary: recall at 2,000, nDCG@10 and each dataset's published metric. Where the data allows: current recall, all values found, contamination. Always: p50 and p95 on the c3 host, indexing cost on the L4, citation validity and access control, and the two crowding diagnostics for every system and domain. | Confirmed (Hemanth, 2026-12-18) |
| 9 | Which statistics and decision rule? | Paired differences against S1 per domain, 95% bootstrap intervals over 10,000 resamples of questions, improved and worsened counts. A clear loss is an interval entirely below zero; a warning is a point estimate below −2 with an interval including zero. Wins are Holm-adjusted; losses never are. Decision rule as in §4. | Confirmed |
| 10 | What does crowding analysis add? | Distinct files per question and the largest single-file share of the 8K budget, for every system and domain. Two generic fixes are candidates for a later round only: drop a level-1 heading that repeats the title, and cap any one file's share of the budget. | Confirmed (Hemanth, 2026-12-18) |
| 11 | Can the frozen commit be 1a54f7b? | No: the generalised alias graph, the dataset loaders and GPU indexing in runs are new code. The freeze is the commit that closes setup, before any result; 1a54f7b stays the Aster reference. | Confirmed (Hemanth, 2026-12-18) |
| 12 | Are S1 and S1t different today? | No. Every unit's index text already starts with its document's title in the current code, so BM25 already has title context. Proposed: S1 and C1 index the unit's text alone; S1t, S7t and S8t add the title. | Confirmed (Hemanth, 2026-12-18) |
| 13 | Is EnterpriseRAG-Bench already run for this design? | No. Its runs used 256-token windows and none of the generalised aliases. Proposed: rerun it through the same ingestion path as every other domain; the RFC-0003 numbers stay as history. | Confirmed (Hemanth, 2026-12-18) |
| 14 | How do local aliases ("the Company", a surname) work, when a query belongs to no document? | Proposed: at ingestion, a unit in the document that defines a local alias gets the full name added to its index text, inside that document only. Global aliases (codenames, tickers) expand the query as now. | Confirmed (Hemanth, 2026-12-18) |
| 15 | What title does a unit get when its dataset has none? | A dataset's own title field when it is not empty (BEIR NQ has Wikipedia titles); otherwise none. A document ID is never a title. A file name follows the existing rule. | Confirmed (Hemanth, 2026-12-18) |
| 16 | Are 10-K filings PDFs? | EDGAR serves 10-K filings as HTML (inline XBRL), rarely as PDF. Proposed: read the filing as published, which needs one generic HTML parser, and report it as the domain's parser test. | Confirmed (Hemanth, 2026-12-18) |
| 17 | How are blind questions labelled over large corpora? | Claude Opus 5.5 judges each candidate in a pool: the six systems' results within the 8K budget plus BM25's top 20 and the meaning-only search's (Qwen's) top 20 over the whole corpus, so the extra depth is not keyword-tilted. Pools are built by a program; no one views the system rankings used to build them. Candidates are shuffled, with no system names, and each is shown with its document title and location in one format for all. One session per question judges all its candidates. Hemanth spot-checks 20 judged candidates per domain. Evidence outside the pool cannot be labelled, and the report says so. | Confirmed (Hemanth, 2026-12-18); amended 2026-12-19: Opus judges, Hemanth spot-checks |
| 18 | Are all questions run in the large sets? | Proposed: a seeded sample of at most 500 answerable questions per dataset, fixed before any result, to bound run time; smaller sets run whole. | Confirmed (Hemanth, 2026-12-18) |
| 19 | Where is indexing done? | On one L4 GPU, full precision. The GPU check found full precision and int8 equal on quality (hybrid recall −0.0 [−0.1, 0.1]). Queries stay on the c3 CPU host and are encoded at full precision too; int8 was dropped after the c3 retime (Hemanth, 2026-12-19). The constitution is amended: queries run on CPU; indexing may use a GPU; CPU indexing must remain supported for self-hosting. | Confirmed (Hemanth, 2026-12-18); Doc update |
| 20 | What are the spending caps? | GCP US$30 and OpenRouter US$10, open-weight models only. | Confirmed (Hemanth, 2026-12-18) |
| 21 | What happens to RFC-0005? | RFC-0006 supersedes it, and its open questions are answered here (rows 22–24). | Confirmed (Hemanth, 2026-12-18) |
| 22 | (RFC-0005) Rules only, or an LLM proposing edges? | Rules only: the plan allows no LLM calls at ingestion for this step. | Confirmed by the plan's text |
| 23 | (RFC-0005) Where do SKUs and shorthand come from for measurement? | No new package. Only alias kinds the corpora hold are measured; the report counts aliases per kind and per domain, and kinds no corpus holds are reported as untested. | Confirmed by the plan's text |
| 24 | (RFC-0005) Do acronyms count as aliases on EnterpriseRAG-Bench? | A short form in brackets after a name ("single sign-on (SSO)") is an alias under the bracket rule. Glossary-wide acronym expansion (the dropped S9a) is not. | Confirmed by the plan's text |
| 25 | Who writes and labels the blind questions, who writes the SEC questions, and who rates the alias sheets? | Claude Opus 5.5 (claude-opus-5-5) through Claude Code, not the API: each task is a fresh headless session (`claude -p`) with no tools, no MCP servers, an empty working folder outside the repo and no saved history, so it has no access to the repo, the code or any result. It does: blind and SEC questions (SEC only after the draw), evidence labels, and G1 alias ratings. Hemanth checks by hand: 15 aliases per domain (Opus's ratings stand at 90% agreement, otherwise Hemanth rates that domain) and 20 judged candidates per domain. Model ID, dates, prompts and raw outputs are saved with the frozen samples. TRACE itself stays open-weights only. The later real-document pilot stays human. | Confirmed (Hemanth, 2026-12-18); amended 2026-12-19: Opus replaces the people (role codes W1–W3, L1–L2, F1 retired for this stage) |
| 26 | Which languages? | English only this round. | Confirmed (Hemanth, 2026-12-18) |
| 27 | What identifies us to EDGAR? | A User-Agent with the company name and a role mailbox, given by Hemanth. No EDGAR download runs before it is set. | Confirmed (Hemanth, 2026-12-18); value to follow |

### Read-back
- **Confirmed:** rows 1–27.
- **Tensions:** None; row 19's amendment settles the constitution conflict.
- **Open decisions:** None. The EDGAR User-Agent value is a G0 input; the role codes are set (row 25).
- **Docs to update after approval:**
  - CONSTITUTION.md (the inference rule, row 19)
  - ARCHITECTURE.md (domain loaders, alias graph, GPU indexing)
  - CODEMAP.md
  - the licence register in `config/sources.py`
  - RFC-0005 (status superseded by this RFC)

## 4. Proposal
- **Phases and gates** (about five weeks for one developer; blind questions, labels and alias ratings by Claude Opus 5.5 with Hemanth's spot checks):
  - **G0, setup.** Every dataset is in the licence register with its revision. Loaders feed each dataset through the normal ingestion path. The alias extractor is generalised and tested on hand-made examples only. The run spec (systems, dataset revisions, question files, samples and the decision rule) is committed before any result.
  - **G1, ingestion.** Every domain is indexed on the L4. The report gives parser failures per file type, units per domain, aliases found, and a manual precision check on 50 sampled aliases per domain. The gate needs parser failures under 1% per format and alias precision of at least 90%; otherwise the extractor is fixed generically first. L1 and L2 rate each sheet on their own, then settle disagreements together; a domain passes at 45 of 50 correct. Precision is reported by domain and by alias kind. If a domain fails, one more fix round is allowed: generic, designed from the sheets only, and checked on a fresh seed. A domain that still fails records the alias graph as failing G1 there, with no further fixes; that fails rule 2, so S8t cannot be the default. No retrieval result is scored until G1 is settled.
  - **Main runs.** All six systems on every domain, original questions, at 2K and 8K.
  - **Confirmation runs.** All six systems on the blind questions and accepted paraphrases, plus a failure analysis for S1 and S8t per domain.
  - **G2, decision.** The rule is applied as written.
- **Alias graph.** It is built only from what the documents say, with the same rules in every domain. It looks for:
  - names followed by a short form in brackets;
  - codename statements;
  - contract definitions ("XYZ Holdings, Inc. (the "Company")");
  - also-known-as wording ("formerly known as", "d/b/a");
  - person-name variants within one document;
  - a ticker next to a company name.

  Codenames and tickers are global. Contract definitions and surnames are local to their document. Not allowed: hand-written lists, external knowledge bases at query time, and LLM calls at ingestion.

  From RFC-0005, kept:
  - Every alias keeps its kind and the file and span that state it.
  - An alias that maps to more than one name is not expanded and is listed in the report.
  - Lineage ("Aster 6" before "Aster 7") is not an alias and is never expanded.
- **Decision rule, fixed before any run:**
  1. **S8t becomes the default** if all of these hold:
     - no domain shows a clear loss against S1 on recall at 8K, for original, paraphrased or blind questions;
     - the gain averaged across domains is positive with an interval excluding zero;
     - p95 is at most 300 ms on the c3 host at 10M tokens for queries up to 64 tokens; longer queries are reported against a 1 s target as a warning, not a failure, and are not truncated for speed. The query encoder's existing 272-token cap (its instruction prefix included) is part of the frozen configuration, not added truncation; BM25 always gets the whole query, and the report gives the share of queries the cap cuts per domain;
     - indexing costs at most $0.05 per 1M tokens.
  2. **The alias graph stays on** if S8t shows no clear loss against S7t in any domain and helps in at least one. Otherwise S7t is the default and the graph becomes an option.
  3. **Title context stays** only if S1t shows no clear loss against S1 and S8t shows no clear loss against S8, in every domain. Otherwise the default ships without it.
  4. **On a clear loss,** the failure analysis comes first, and any fix is generic and rerun on every domain.

  Averaging is with equal weight per domain, resampling questions within each domain. Holm adjusts the wins, with one-sided bootstrap p-values per domain and wording.

## 5. Alternatives considered
- **More Aster 7 variants.** Rejected by Hemanth: with about twenty systems on 59 questions, more comparisons there add chance wins, not evidence.
- **FinanceBench for finance.** Its public sample is CC BY-NC 4.0. The in-house SEC set replaces it and also tests parsing of long filings with tables.
- **BEIR only.** It is plain text, so it tests search but not parsing, and its questions often reuse document wording. It covers two of the six domains.
- **Wikidata or an LLM for aliases.** Kept out of the default. External sources may be tested later as a separate option.

## 6. Risks and objections
- **Benchmark questions favour keyword search.** Generated questions often reuse document wording. Paraphrases and blind questions are the guard.
- **Wrong aliases.** Surnames and "the Company" can link the wrong things. Local scoping and the 50-alias precision check are the guard.
- **Plain-text corpora skip the parser.** Parsing evidence comes only from Aster 7, the SEC filings and LegalBench-RAG.
- **Licence drift.** If BEIR sets cannot be cleared, the specialist domain shrinks to the cleared ones, and the report says so.
- **Pooling bias.** Blind questions labelled from the six systems' pooled results favour what those systems find. BM25's and Qwen's top 20 widen the pool; evidence outside it cannot be labelled, and the report states it.
- **Model-written questions and labels.** Questions written by a model may share its phrasing habits, and its judgements can be wrong. The writers never see document text, every session is fresh and kept apart from the repo and results, and Hemanth's spot checks measure agreement; the report gives the agreement rates.
- **Document crowding.** Title context adds the title to every unit and could let a few long documents fill the budget, as heading context did on Aster 7. The crowding diagnostics make this visible; fixes wait for a later round.
- **BEIR NQ size.** About 2.7M passages is roughly 16 times the 20M tier. The BM25 index may need a larger-memory host for queries, which is checked before the run and costed.
- **Still no real customer data.** Passing shows the default generalises across public domains. A redacted real document set remains the final test before any sales claim.

## 7. Impact
**Repos touched:** `memondemand`. It reuses the RFC-0004 ingestion, scorer and title rule, and the RFC-0003 statistics. It adds:
- dataset loaders
- a generic HTML parser
- the generalised alias graph
- GPU indexing in benchmark runs
- the six-system runner
- the report sections above

**Constitution check:**
- *Local CPU inference.* Queries, BM25 and the dense query encoder stay on the c3 CPU host. Document embedding runs on a GPU, which the rule as written does not allow, so the constitution is amended (Hemanth, 2026-12-18): "Queries run on CPU. Document indexing may run on a GPU; CPU indexing must remain supported for self-hosting. A run records its host, weights and environment." CPU indexing stays covered by the existing code and tests.
- *Licences.* Every dataset is checked for commercial use before download and registered with its revision.
- *Licence check, 2026-12-18,* from the datasets' own licence pages, cards and papers; nothing downloaded. Revisions are those read on that date.
  - **Usable:**
    - CUAD, ContractNLI and MAUD: CC BY 4.0.
    - ArguAna: CC BY 4.0 on its Zenodo record.
    - SciFact: claims CC BY 4.0 and abstracts ODC-By 1.0, per its own LICENSE.md; the BEIR paper's "CC BY-NC 2.0" is taken as wrong.
    - BEIR NQ: CC BY-SA, version 3.0 in the BEIR paper and 4.0 on its card. Share-alike applies to anything derived from it.
    - SEC filings: sec.gov says the information "may be copied or further distributed … without the SEC's permission".
  - **Excluded:**
    - FinanceBench: CC BY-NC 4.0.
    - FiQA-2018: its site is quoted as allowing non-commercial use only.
    - TREC-COVID: CORD-19 is licensed for text and data mining only, with mixed per-article copyright.
  - **Dropped by Hemanth:**
    - PrivacyQA: no data licence; the repository's MIT file is copied code boilerplate.
    - NFCorpus: "free to use for academic purposes", other uses by permission of NutritionFacts.org.
  - **Optional, pending legal review:** MultiHop-RAG. The authors' release is ODC-BY, but the news text is from third-party publishers and no statement covers its copyright. It does not block G0.
  - **News, usable:** English Wikinews (en.wikinews.org/wiki/Wikinews:Copyright, oldid 4991371, checked 2026-12-19):
    - text published before 25 September 2005 is public domain;
    - text from then until 15 December 2024 is CC BY 2.5;
    - text after 16 December 2024 is CC BY 4.0;
    - the page states no licence for articles dated 25 September 2005 or 16 December 2024, so those are excluded;
    - reuse is attributed to "Wikinews";
    - images are excluded, since their copyright varies.
    Wikinews is closed and read-only. The pinned dump is enwikinews-20261201-pages-articles.xml.bz2, with Wikimedia's SHA-1 checked and its sha256 recorded in the register.
  - **Effects:**
    - The `BeIR/*` cards all say CC BY-SA 4.0 and contradict the original sources, so the register cites the originals.
    - LegalBench-RAG runs on CUAD, ContractNLI and MAUD.
    - The specialist domain is SciFact and ArguAna.
    - BEIR NQ runs on a seeded subsample of its corpus: all evidence of the 500 sampled questions plus seeded distractors, up to 20M tokens, the size of EnterpriseRAG-Bench 20M. The report says so.
    - The news domain is Wikinews with blind questions only. MultiHop-RAG runs as an extra only if legal clears it.
    - EDGAR asks automated clients for a User-Agent naming a company and a contact address (row 27). It is used only for EDGAR.
- *Citations.* Every unit keeps its source, span and version hash. Citation validity is reported per domain. Access-control checks run where the data has permissions (EnterpriseRAG-Bench, Aster 7) and are marked not applicable elsewhere.
- *Test questions separate from tuning.* Nothing is tuned; the run spec is committed before any result.

**Cost / performance / security notes:**
- **Indexing:** about 400M tokens, mostly BEIR NQ. At $0.023 per 1M tokens on the L4 that is about $10, plus host time.
- **Queries** on the c3 host: a few dollars.
- **Paraphrases** on OpenRouter: about $5. The key has $2.29 left of its earlier $10 cap.
- **Caps:** GCP US$30; OpenRouter US$10, open-weight models only. Every VM is deleted after its run.
- **Grading cost.** The Opus sessions run on Hemanth's Claude Code plan, not the API: no API key and no separate budget. Each session's reported token use is saved with its output.
- **Data:** SEC filings are fetched with the User-Agent of row 27, under 10 requests per second. No personal data is collected.

## 8. Cross-repo contract (only if classification is `api`)
N/A, internal.

## 9. Out of scope
- Any new system or variant, including heading-path context and the two crowding fixes.
- Per-domain tuning of any setting.
- Real customer data.
- The full-corpus run, parked earlier; it becomes its own RFC.
- Non-English documents.
- LLM calls at query time or at alias extraction.

## 10. Open questions
_None._

## Changes
- 2026-12-19: The latency rule applies to queries up to 64 tokens on the reference host. Longer queries are reported against a 1 s target as a warning, not a failure, and are not truncated for speed. The report gives p50 and p95 by query length (up to 32, 33–128 and over 128 tokens). Before the freeze, S7t and S8t are retimed on the c3 with both full-precision and int8 query encoders. Reason: in the dry run, ArguAna's whole-argument queries took over 1 s on the CPU, while short queries were near the limit (Hemanth)
- 2026-12-19: The news domain is English Wikinews with blind questions only. MultiHop-RAG becomes an optional extra if legal clears it, and no longer blocks G0. The Wikinews licence was re-checked and its dump pinned. Role codes are set: writers W1–W3, labellers L1–L2, SEC author F1 (Hemanth)
- 2026-12-19: Query encoding uses full precision, like indexing; int8 is dropped. On the c3, full precision gave p95 155–180 ms on queries up to 64 tokens and 393–400 ms on longer ones, while int8 was slower with the same recall (runs/c3-report-full, runs/c3-report-int8). The encoder's 272-token cap is accepted as part of the frozen configuration. BM25 keeps the whole query, and the report gives the share of queries cut per domain; ArguAna's is 177 of 500 (Hemanth)
- 2026-12-19: A sixth system, S8: the hybrid with the alias graph over S1's units, with no title context. Rule 3 now also requires that S8t show no clear loss against S8 in any domain for title context to stay. Reason: title context lowered evidence recall three times in earlier results (S8 on Aster 7 paraphrases −5.9; S1t against S1 on Aster 7 paraphrases −7.1 in the dry run; S7t below S1 on Aster 7 original wording in the dry run). The report also lists every domain where S7t, the fallback default under rule 2, is below S1 (Hemanth)
- 2026-12-19: BEIR NQ's corpus (2.68M passages, about 270M tokens) is subsampled: every evidence passage of the 500 sampled questions plus seeded distractors, up to 20M tokens. Reason: with S8, the full corpus needed about 21 L4 hours (about $16–20) and a 64 GB host, most of the $30 GCP cap. Retrieval over a subsample is easier than over the full corpus, so NQ's absolute recall is not comparable with published BEIR results; the paired differences between systems still are (Hemanth)
- 2026-12-19: G1 amendment, not a crash fix. On the seed-1 alias sheets, LegalBench-RAG's contract definitions mostly named the last words before the parenthesis ("Merger" ← "Company", "Guarantor" ← "Delaware Corporation"), so LegalBench is treated as a G1 fail pending L1/L2's rating. The extractor is fixed generically, designed only on those sheets: (a) X (the "Y") is document-scoped and never enters the global graph; (b) the name is the whole capitalised phrase before the parenthesis, rejected when it is a phrase tail, a description, only generic words, or a term the document defines in quotes; (c) a surname needs a person name that is the whole capitalised run, which also removes NQ and ArguAna's partial names. Every domain's graph is rebuilt and fresh 50-alias sheets are drawn with a new seed (20261219) for re-rating. T013's S7t vectors are unchanged; S8 and S8t re-embed only the units whose aliased text changes. No retrieval result was scored or read before the fix; the freeze moves to a new commit that records the amendment (Hemanth)
- 2026-12-19: G1's alias check is settled by two raters: L1 and L2 rate each sheet alone, then settle disagreements together; 45 of 50 correct per domain passes; precision is reported by domain and alias kind. One more generic fix round is allowed for a failing domain, designed from the sheets only and checked on a fresh seed; a domain still failing records the alias graph as failing G1 there, which counts against S8 as a rule 2 failure, with no further fixes. Scoring waits until G1 is settled (Hemanth)
- 2026-12-19: The SEC set is a seeded draw. Population: every company with an original 10-K (form 10-K exactly; no 10-K/A or 10-KT) filed in calendar 2025, each company's latest one, from EDGAR's quarterly full indexes; companies with no SIC division are excluded and counted. About 40 are drawn with the project seed, spread evenly across SIC divisions (a division with fewer companies gives all it has). Only each filing's primary document is read, not its exhibits. Accession numbers and sha256 hashes are pinned in config/sec_filings.json and recorded as a freeze amendment before any result. F1 writes questions only after the draw. The filings are embedded in the post-G1 L4 session together with the changed LegalBench units (Hemanth)
- 2026-12-19: For the cross-domain stage, Claude Opus 5.5 replaces the human raters and question writers, run through Claude Code (fresh headless sessions with no tools and no MCP servers by the command flags, and an empty working folder), not the API. Each session's own recorded tool and MCP lists (empty) are saved with its output; the model's answer about its tools is not relied on. Later the same day: pools add Qwen's top 20 beside BM25's; pools are built by a program and no one views the rankings; every candidate is shown with its document title and location in one format; one session per question; Opus also reviews the SciFact and LegalBench-RAG paraphrases (H1 checks 15 per domain, 14 of 15 to stand). G1: Opus rates each alias sheet in a fresh session with only the sheet and the rating guide; Hemanth hand-rates 15 aliases per domain, and Opus's ratings stand where it agrees on at least 90%, otherwise Hemanth rates that domain; the pass rule stays 45 of 50. Blind questions: three separate Opus sessions (newcomer, expert, manager) given only domain descriptions and titles or company names, never document text; SEC questions only after the draw; questions frozen before any labelling. Evidence labels: pools from all six systems plus a full-text search, shuffled with no system names; Opus judges each candidate; Hemanth spot-checks 20 per domain; the report says unpooled evidence can't be labelled. Grading sessions have no access to the repo, the code or any result. Model ID, dates, prompts and raw outputs are saved with the frozen samples. TRACE stays open-weights only; the later real-document pilot stays human. Recorded as a freeze amendment before any scoring (Hemanth)
- 2026-12-20: Overnight grading details: blind-question counts per domain (Wikinews 40, SEC 30, LegalBench-RAG 30, EnterpriseRAG-Bench 30, SciFact 20); three-level labels with "relevant" as evidence and "unanswerable in pool" questions excluded and counted; a second shuffled G1 pass with disagreements as no; fix-round seed 20261220; H1 checks after the run (14 of 15; 18 of 20 for labels), results provisional until then (Hemanth)
