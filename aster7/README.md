# Aster 7 messy product corpus: retrieval eval for product briefs

A small, deliberately messy document set about a fictional phone lineup, plus 44 questions with gold evidence. It tests one thing: **when someone builds a product brief, does retrieval return every source that states a fact, including the sources that contradict each other, with the right file attached?** Resolving the conflicts is downstream work and out of scope.

Everything is fictional: the company (Halden Mobile), the products, people and numbers.

## The scenario

Halden launches the **Aster 7 lineup** next month: Aster 7, Aster 7 Pro and Aster 7 Pro Max, one product brief for all three. The information is spread over 20 files written by different teams at different times:

- Early documents use codenames (Project Kestrel; K1, K2, K3; K0 for a Lite model that was later cancelled).
- Specs changed over time: drafts, a stale launch deck and a stale retail FAQ still carry old numbers.
- Launch dates moved by email after the PRD was approved.
- The previous generation (Aster 6, codename Heron) has its own brief with similar numbers, and its end-of-sale date changed in Slack.
- Some files are traps: a meeting room named "Kestrel Room" booked on the new announcement date, an unrelated tablet PRD with the same RAM and charger, an exact duplicate of the PRD.

## Files

| File | Type | Date | Role |
| --- | --- | --- | --- |
| PRD_Aster7_Family_v1.2.docx | docx | 2026-11-03 | Current PRD; specs table; launch dates now out of date |
| Copy of PRD_Aster7_Family_v1.2.docx | docx | 2026-11-03 | Exact duplicate; counts as the same evidence |
| PRD_Kestrel_v0.3_DRAFT.docx | docx | 2026-05-12 | Superseded draft, codenames only |
| Aster7_Launch_Deck_v2.pptx | pptx | 2026-09-22 | Stale deck: 6.7-inch, 16 GB, 5x on Pro, $1,199, 33 hrs; speaker notes |
| 2026-10-14_Kestrel_spec_review_notes.md | md | 2026-10-14 | Decisions: 6.78 in panel sold as 6.8, Pro to 12 GB, 16 GB rejected |
| 2026-11-20_launch_sync.txt | txt | 2026-11-20 | Rough notes: claim pending, colors, brief deadline |
| email_Aster7_launch_dates_moved.eml | eml | 2026-12-02 | Latest dates: announce Jan 26, GA Feb 5, pre-orders |
| email_Aster7_pricing_proposal.eml | eml | 2026-11-27 | Pricing proposal and approval in one thread |
| Claims_Register_Aster7.xlsx | xlsx | 2026-11 | 12 claims: approved, rejected, pending, withdrawn |
| Messaging_Guidelines_Aster7.pdf | pdf | 2026-10-30 | Naming, tagline, superlatives, battery wording |
| HW_spec_sheet_K-series_rev4.csv | csv | 2026-10-28 | Engineering values by codename (6.78, 5050 / 4925 mAh) |
| slack_kestrel-launch_export.json | json | 2026-09 to 12 | Rumours, decisions, the latest end-of-sale change |
| Retail_Training_FAQ_DRAFT.docx | docx | 2026-08-20 | Stale and wrong: 8 GB Pro, Jan 29, 5x on Pro, Lite planned |
| Product_Roadmap_FY27.xlsx | xlsx | 2026-11-10 | Old dates, lifecycle rows, cancelled Lite |
| Device_Lifecycle_Policy_2026.pdf | pdf | 2026-03 | End of sale and support for Aster 6; 5-year rule |
| email_SolenDisplay_panel_quote.eml | eml | 2026-10-08 | Supplier: 6.78-inch panel, 2,600 nits |
| Aster6_Product_Brief_2025.pdf | pdf | 2025 | Previous generation; wrong product for most questions |
| Orion_Tab_2_PRD.docx | docx | 2026 | Unrelated tablet (distractor) |
| email_Kestrel_room_booking.eml | eml | 2026-12-03 | Meeting-room booking (lexical trap) |
| Company_newsletter_Dec2026.md | md | 2026-12 | Mentions the launch with no facts (light distractor) |

Do not index `eval/` or this README: they contain the answers.

## The questions (`eval/questions.jsonl`)

44 questions in 15 categories: specs, specs with conflicts, dates and lifecycle, pricing, claims, messaging, lineup and codenames, a decision trail, 3 that cannot be answered from the corpus, and 1 control question about the tablet.

Each question has:

- `question` and `question_paraphrase`: the paraphrase avoids the documents' wording (for example "How big is the screen on the largest phone in the new lineup?"). Run both; the gap shows how much a method depends on keyword overlap.
- `evidence`: every source a good retriever should return. Each item has `files` (allowed file names), `anchor` (a short string that must appear in the returned text), `value` (what that source says), `variant` and `status` (current, superseded, stale, pending, rejected...). Conflict questions also have `canon`, the normalised value used to check that every side of the conflict was returned.
- `must_not`: files that must not be returned (wrong product or lexical traps).

Example: "What is the display size of the Aster 7 Pro Max?" expects 7 sources with values 6.8, 6.7 and 6.78, and must not return the Aster 6 brief, whose Pro model is also 6.7-inch.

## How to run

1. Index `corpus/` with your system, keeping the file name on every returned unit.
2. For each question, write one JSONL line, results in rank order:
   `{"qid": "Q01", "results": [{"file": "PRD_Aster7_Family_v1.2.docx", "text": "..."}, ...]}`
3. Score: `python3 eval/score.py eval/questions.jsonl run.jsonl --budget 1000`
4. Repeat with `question_paraphrase`.

**Budget matters.** The whole corpus is only about 3,000 tokens, so an 8K budget returns everything and every method scores 100%. Use one of two modes:

- **Standalone:** budget 500 and 1,000 tokens.
- **Haystack (recommended for real comparisons):** add these 20 files to the EnterpriseRAG-Bench 10M-token tier, then score at the usual 8K budget. The haystack supplies scale; this set supplies the messy, conflicting cases.

Metrics: `evidence_recall` (gold sources returned), `current_recall` (the latest truth returned), `conflict_coverage` and `all_values` (every side of a conflict returned), `contamination` (wrong-product or trap files returned). Units count as a hit only if their text contains the anchor, so keep table rows together with their label when you split documents.

## Baseline (BM25 smoke test, standalone)

`eval/bm25_smoke_test.py` is a tiny BM25 over the reference extractor's units, only there to prove the harness works. These numbers need the parser versions pinned in `requirements.txt` (222 units); other versions split files differently. Run with `uv run --no-project --with-requirements requirements.txt python3 eval/bm25_smoke_test.py ...`.

| Questions | Budget | Evidence recall | All conflict values found | Contamination |
| --- | ---: | ---: | ---: | ---: |
| Original wording | 500 | 0.63 | 0.46 | 0.29 |
| Original wording | 1,000 | 0.80 | 0.69 | 0.32 |
| Paraphrased | 500 | 0.39 | 0.15 | 0.32 |
| Paraphrased | 1,000 | 0.52 | 0.39 | 0.34 |

## Tools

- `eval/validate.py corpus eval/questions.jsonl`: confirms every anchor is in its file (currently 0 problems).
- `eval/extract.py`: the reference text extractor (docx paragraphs and table rows, slides and notes, sheet rows, PDF lines, email bodies, Slack messages).
- `gen_corpus.py` and `gen_questions.py`: regenerate everything. Change values there, never by hand, then rerun the validator.

## Limits

- One author wrote both the documents and the questions, so the questions may follow the documents' structure more closely than real users would. Have someone who has not read the files write 20 more questions from the brief template alone.
- It is small: 20 files, 44 questions. Treat results as a diagnostic, and scale it up (more products, longer documents, scanned PDFs) before drawing firm conclusions.
