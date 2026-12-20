---
id: 005-cross-domain-confirmation
spec: spec.md
spec_version: 9d0a08e08138b1483f5793c84a8edc5a53e3e8119adde7f631ac2522c2f726d3
status: not-run
created: 2026-12-18
---

# Evaluations: Cross-domain confirmation of the default retriever

| ID | Scenario | Input | Expected | Covers | How checked |
| --- | --- | --- | --- | --- | --- |
| E1 | Passage with an empty title field | BEIR-style document id "4983", title "" | index text starts with the passage; "4983" appears nowhere in it | AC-1 | pytest |
| E2 | Each alias pattern | six hand-written sentences, one per pattern, plus two contracts each defining "the Company" and two people named Smith | six aliases with kind and span; each contract's "the Company" reaches only its own units; "Smith" not expanded | AC-2 | pytest |
| E3 | S1 against S1t | one titled document | S1 index text equals the evidence; S1t's is "title\nevidence" | AC-3 | pytest |
| E4 | One clear loss | six domains, five with +5 [2, 8], one with −4 [−7, −1] | outcome "named domain needs a fix", naming that domain | AC-4 | pytest |
| E5 | Changed run spec | frozen.json hash of the run spec, then budget changed to 9,000 | runner refuses with the changed field named; with a recorded crash fix on a code file, it runs | AC-5 | pytest |
| E6 | Pool, judging and persona questions | five units from two systems, BM25 and Qwen lists overlapping, in two orders; three persona sessions over 300 documents | the pool is deduplicated and its order identical whichever system found what; every candidate line has the same title-and-location format and no system name; one session judges all of a question's candidates; persona prompts hold no document text; 30 questions frozen with their sha256 and never rewritten | AC-6 | pytest |
| E7 | Crowding diagnostics | 8K results with 3 files, one taking 5,000 tokens | distinct files 3, largest share 0.625, for every system and wording in results.json | AC-7 | pytest |
| E8 | Splitting | text with 3 paragraphs, a table with header and 2 rows, and one 600-token paragraph | units follow paragraphs and rows (rows keep the header); the long paragraph becomes 3 units ≤ 256 tokens | AC-8 | pytest |
| E9 | Seeded samples | 1,200 questions with 30 unanswerable, seed fixed | the same 500 ids on two runs; unanswerable ones absent from recall | AC-9 | pytest |
| E10 | Rejected paraphrase | 40-question review with 3 rejected | the 3 absent from decision tables, listed as rejected | AC-10 | pytest |
| E10b | Opus paraphrase review | 40 pairs, Opus rejects 3; H1 checks 15 and differs on 1 | H1's copy has 15 blank rows; at 14 of 15 Opus's decisions stand and 37 are accepted | FR-6 | pytest |
| E11 | Report order | a finished fixture run | headings in RFC-0006 §2 order, then gate records | AC-11 | pytest |
| E12 | Unregistered dataset | a loader call for a name not in the register, or with an empty revision | refusal before any request; mocked client sees no call | AC-12 | pytest |
| E13 | Hostile HTML | 10-K-like HTML with nested tables, inline XBRL tags, scripts and a 2 MB page | text and table rows kept, scripts dropped, no exception | FR-1 | pytest |
| E14 | Lineage and ambiguity | "Aster 6 (predecessor of Aster 7)"; "Pro" naming two products | neither expanded; both listed in the report's alias section | FR-3 | pytest |
| E15 | Warnings and Holm | one domain at −3 [−6, 1]; six wins with p 0.001–0.04 | one warning listed; wins kept after Holm match the hand-computed set | FR-9 | pytest |
| E16 | Gold span missing after parsing | a question whose evidence text is absent from the parsed document | question excluded with reason, counted for G1 | FR-1, FR-5 | pytest |
| E17 | CPU indexing still works | the fixture domain indexed with device "cpu" and with the stub "cuda" | identical units; vectors reused only when unit-text hashes match | NFR-1 | pytest |
| E18 | Guardrail: citations | every returned unit in the fixture run | resolves to its source, span and version hash | guardrail: citations | pytest |
| E19 | No names or keys in run files | a fixture run with role codes and an OpenRouter key in the environment | no key, name or contact address in any run file | NFR-5 | pytest |
| E21 | Latency by query length | per-question times and query lengths of 10, 40, 64, 100 and 300 tokens; a fixture run whose long queries take 1.5 s | bands up to 32, 33–128 and over 128; the decision uses p95 over queries up to 64 tokens; long queries over 1 s are a warning, not a reason | FR-8, FR-10 | pytest |
| E22 | Wikinews articles | a dump fixture with a published article (link templates, a reference, an image with a caption, a table, a sources section), a draft, an article dated 16 December 2024, a redirect and a talk page | only the published article is read, as plain text with link labels kept and the rest removed; the draft and the boundary-day article are listed as excluded with their reasons | FR-1, FR-13 | pytest |
| E23 | LegalBench-RAG spans | an archive fixture whose file name is composed Unicode while the benchmark spells it decomposed | the question is kept and its span maps onto the evidence text in the parsed document | FR-1, FR-5 | pytest |
| E24 | Product-brief scoring and access | a three-file fixture with permissions, one question whose anchor is in one file and whose `must_not` file also matches | recall and current recall come from the spec 004 package scorer, contamination is reported, and the access check finds no unauthorised unit | FR-8, FR-11 | pytest |
| E25 | Reviewed company paraphrases | review decisions accepting two rewrites and rejecting one | only the accepted rewrites are paraphrases | FR-6 | pytest |
| E26 | Title rule on S8 and the fallback flag | decision rows where S8t gains on BM25 and S1t does not lose, then the same with a clear S8t loss against S8; an S7t row below S1 | title context kept, then dropped with the domain named; the S7t row is listed as the fallback below BM25 | FR-10, FR-11 | pytest |
| E27 | Subsampled corpus | 100 ten-token passages, two of them gold, a 200-token limit, given in two orders | both gold passages kept, 20 passages in all, and the same set from either order | FR-5 | pytest |
| E28 | Frozen question samples | a two-question sample frozen for one domain, then the same sample, a one-question sample, and a domain never frozen | the same sample passes; the changed one and the unfrozen domain are refused | FR-12 | pytest |
| E29 | Alias spans (G1 amendment) | a contract with whole names, descriptions ("a Delaware Corporation"), generic names ("the Company", "Section 8"), a term defined in quotes, a phrase tail ("Subsidiary of Parent") and a name inside its alias; a text with partial and whole person names | only the whole names survive, document-scoped and never expanded; only the whole person names give surnames | FR-3 | pytest |
| E30 | G1 alias rating | a 50-alias sheet rated by Opus (a fake session); H1's 15-row check agreeing on 14, then on fewer; sheets at 44/50, 11/12, 10/12; a decision where one domain's alias graph failed G1 | the prompt holds only the guide and the sheet's rows; H1's copy has 15 blank rows and the guide; no agreement before H1 rates; at 14 of 15 Opus's ratings stand (45 of 50 passes, shares by kind), below that H1's full rating stands; 44/50 and 10/12 fail, 11/12 passes; S8t is not the default and the reason names the domain | FR-3, FR-10, FR-11 | pytest |
| E32 | Grading-session isolation | a session whose own init record lists no tools, then one listing a tool | the command carries --tools "", --strict-mcp-config and an empty MCP config, the prompt goes on stdin; the record saves the empty tool and MCP lists with the prompt and output; the session listing a tool is refused and nothing is saved | FR-7, FR-11 | pytest |
| E31 | SEC set | a form index with an amended, a transition and two original 10-Ks for one company; divisions of size 1, 50, 50 and 0 drawing 9; EDGAR answering 429 then 200, then 403 three times; a filing matching and differing from its pin | each company's latest original 10-K only; 1, 4, 4, 0 and the same draw in any order; a 600 s wait, a cached second read, a stop after three refusals, every request with the User-Agent; the differing filing refused | FR-5, NFR-4 | pytest |
| E20 | Manual checks | spec §8 steps 2–4 | as stated there | spec §8 | manual |

## Scenario catalogue (things real users will do that nobody wrote down)
- A filing where the company name appears only in a logo image: the title still comes from the filing's metadata.
- Two contracts in one corpus with the same file name: units keep distinct document ids.
- A blind question whose answer is in no document: labelled unanswerable and kept out of recall.
- A labeller who finds evidence outside the pool through their own search: it counts as gold.
- A domain where the alias graph finds nothing: S8t equals S7t and the report says so.
