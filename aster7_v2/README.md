# Aster 7 messy product corpus, v2: retrieval eval for product briefs

A realistic-size, deliberately messy document set about a fictional phone lineup, with 59 questions and gold evidence. It tests one thing: **when someone builds a product brief, does retrieval return every source that states a fact, including the sources that contradict each other, with the right file attached?** Resolving the conflicts is downstream work and out of scope.

Everything is fictional: the company (Halden Mobile), its products, people, suppliers, carriers and numbers.

## What changed from v1

| | v1 | v2 |
| --- | ---: | ---: |
| Files | 20 | 51 |
| Corpus size | about 3,000 tokens | about 145,000 tokens |
| Median file | about 150 tokens | about 1,200 tokens |
| Largest files | under 500 tokens | Slack export about 37K, PRD about 12K, draft PRD about 6K, deck about 5K |
| Questions | 44 | 59 (56 answerable) |
| Gold evidence items | 124 | 154 |

The facts, conflicts and the original 44 questions are the same as v1. In v2 the facts are buried inside long documents. The current PRD has background research, personas, 70 user stories, a 120-row requirements table, an 80-row test plan and risks; its spec table sits in Appendix A near the end. The launch deck has 30 slides with speaker notes, and the Slack export has about 2,300 messages, of which 7 matter.

## The scenario

Halden launches the **Aster 7 lineup** next month: Aster 7, Aster 7 Pro and Aster 7 Pro Max, with one product brief for all three. Information is spread across PRDs, a stale deck, 14 sets of meeting notes, Slack, email threads with quoted history, a claims register covering four products, an engineering spec sheet with about 350 rows, a roadmap, policies, and a stale retail FAQ.

- Early documents use codenames (Project Kestrel; K1, K2, K3; K0 for a cancelled Lite).
- Specs changed over time; drafts, the deck and the FAQ still carry old numbers.
- Launch dates and the wave 1 country count changed by email after the PRD was approved.
- The previous generation (Aster 6, codename Heron) has a brief with similar numbers, and its end-of-sale date changed in Slack.
- **Near-miss traps:**
  - a competitor analysis with 6.7-inch and 6.8-inch phones, 16 GB of RAM, and prices of $1,199 and $699;
  - a laptop called Halden Slate 14 (16 GB of RAM; "Slate" is also a Pro Max colour);
  - room bookings for the "Kestrel Room" on the new announcement date and the new availability date;
  - an Orion Tab 2 tablet PRD;
  - an exact duplicate of the PRD.

## Files

| Group | Files |
| --- | --- |
| Product requirements | PRD_Aster7_Family_v1.2.docx (current); Copy of PRD_Aster7_Family_v1.2.docx (duplicate); PRD_Kestrel_v0.3_DRAFT.docx (superseded) |
| Marketing | Aster7_Launch_Deck_v2.pptx (stale); Messaging_Guidelines_Aster7.pdf; Claims_Register_All_Products.xlsx; Competitive_Analysis_Q4_2026.pdf (trap) |
| Engineering | HW_spec_sheet_K-series_rev4.csv; Eng_Status_*.docx (5 weekly reports); email_SolenDisplay_panel_quote.eml |
| Meetings | 14 notes files (.md and .txt); only the 2026-10-14 spec review, 2026-11-05 packaging review and 2026-11-20 launch sync hold key facts |
| Launch | email_Aster7_launch_dates_moved.eml; email_carrier_certification_status.eml; email_Aster7_pricing_proposal.eml; Product_Roadmap_FY27.xlsx (stale dates); Launch_Readiness_Tracker.xlsx; Press_Tour_Plan_Aster7.docx |
| Retail and support | Retail_Training_FAQ_DRAFT.docx (stale); email_retail_training_schedule.eml; Support_Readiness_Plan_Aster7.docx |
| Lifecycle | Device_Lifecycle_Policy_2026.pdf; Aster6_Product_Brief_2025.pdf (previous generation) |
| Chat | slack_kestrel-launch_export.json |
| Other products (traps) | Orion_Tab_2_PRD.docx; Halden_Slate_14_Laptop_PRD.docx; Aster7_Cases_and_Accessories_PRD.docx |
| Noise | room booking emails (4); legal reminder email; newsletters (2); HR parental leave policy |

Do not index `eval/` or this README: they contain the answers.

## Questions (`eval/questions.jsonl`)

59 questions. Every question has an original wording and a paraphrase that avoids the documents' terms.

| Group | Categories | Count |
| --- | --- | ---: |
| Conflicts | spec, date, price, lineup and buried conflicts | 17 |
| Single facts | spec, date, price | 14 |
| Facts buried in long documents | buried | 11 |
| Claims and messaging | claims, messaging | 8 |
| Lineup and codenames | lineup, codename, decision trail | 5 |
| Cannot be answered | negative | 3 |
| Control (tablet) | control | 1 |

Each evidence item has allowed `files`, an `anchor` string, the `value` that source states, the `variant`, and a `status` (current, superseded, stale, pending, rejected...). Conflict questions also have `canon`, the normalised value used to check every side of the conflict was returned. `must_not` lists wrong-product and trap files.

**Denominators (points per question):**

- evidence recall and contamination: 56 answerable questions, so 1.8 points each;
- current recall: 38 questions, 2.6 points each;
- conflict coverage and all values found: 17 questions, 5.9 points each;
- false confidence: 3 questions, 33 points each.

## How to run

1. Install the pinned parsers: `pip install -r requirements.txt` (scores depend on parser versions).
2. Index `corpus/` with your system, keeping the file name on every returned unit.
3. For each question, write one JSONL line, results in rank order: `{"qid": "Q01", "results": [{"file": "...", "text": "..."}, ...]}`.
4. Score: `python3 eval/score.py eval/questions.jsonl run.jsonl --budget 8000`.
5. Repeat with `question_paraphrase`.

At about 145K tokens, an 8K budget covers about 5% of the corpus, so standalone runs at 2K and 8K are now meaningful. The haystack mode (adding these files to the EnterpriseRAG-Bench 10M tier) is still the best test of scale.

**Matching.** A returned unit counts when it comes from an allowed file and contains the anchor as whole words, ignoring case, spacing and the separators | , ; and tab. Spec anchors are table rows, such as `RAM | 8GB | 12GB | 16GB`. A parser that splits a row into separate cells, or a PDF parser that loses cell order, will miss them; that is intended, because a value without its label is useless downstream. The reference extractor makes one unit per PDF page for this reason.

## Baseline (BM25 smoke test, standalone)

`eval/bm25_smoke_test.py` runs a plain BM25 over the reference extractor's units. It is a harness check, not a tuned system.

| Wording | Budget | Evidence recall | Current recall | All conflict values | Contamination |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 2,000 | 0.73 | 0.68 | 0.65 | 0.11 |
| Original | 8,000 | 0.81 | 0.79 | 0.76 | 0.21 |
| Paraphrased | 2,000 | 0.25 | 0.30 | 0.06 | 0.11 |
| Paraphrased | 8,000 | 0.36 | 0.37 | 0.18 | 0.16 |

The gap between the original and paraphrased rows is the keyword dependence this set is built to expose.

## Tools

- `eval/validate.py corpus eval/questions.jsonl`: checks every anchor is in its file (currently 0 problems), that no text answers the not-answerable questions, and lists which files mention key conflict values.
- `eval/extract.py`: the reference extractor.
- `eval/score.py`: the scorer.
- `gen_corpus.py`, `pools.py` and `gen_questions.py`: regenerate everything from a fixed seed. Gold facts live only in `gen_corpus.py`; filler in `pools.py` must never state a gold fact. Change values in the generators, never by hand, then rerun the validator.

## Limits

- One author wrote both the documents and the questions. Have someone who has not read the files write 20 to 30 more questions from the brief template.
- The filler is generated from pools of paragraphs, so the same paragraphs recur across documents. Real teams repeat themselves too, but less evenly. This can make keyword statistics slightly unrealistic.
- No scanned PDFs or images of tables yet.
- One product family. Treat results as diagnostic, and confirm conclusions on the haystack and, ideally, on a real redacted product folder.
