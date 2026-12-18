---
id: 003-retrieval-fixes-and-paraphrase
spec: spec.md
spec_version: 25ddc9bc68cffc3dbc9b4e0faaa5bad167808bfd1350708077cae5ba7de5482d
status: not-run
created: 2026-12-18
---

# Evaluations: Retrieval fixes, flat learned ranking and paraphrased questions

| ID | Scenario | Input | Expected | Covers | How checked |
| --- | --- | --- | --- | --- | --- |
| E1 | Shared words and thirds | A question "What GIF did Alan make for the QBR?" with a gold document containing "GIF" and "QBR"; nine fixture questions with known fractions | Shared words are exactly {gif, alan, qbr}; stop words are excluded; cut points split the nine into 3/3/3 and a later paraphrase is binned with the same cuts | AC-5 | `tests/test_fixes.py` |
| E2 | Rewrite and check | Mocked rewriter and checker responses with usage cost | The rewrite prompt contains the shared words and no document text; the verdict, overlap after, provider, model and cost are recorded; the review file has the seeded 40 rows | AC-1 | `tests/test_fixes.py` |
| E3 | Checker says DIFFERENT, or replies with neither word | Mocked responses "DIFFERENT: drops the date" and "maybe" | Both are failed checks and are excluded from paraphrased scoring, with counts reported | AC-1, spec §7 | `tests/test_fixes.py` |
| E4 | Cap and key | Spent total US$1.999 with a request whose worst case is US$0.01; no OPENROUTER_API_KEY | The stage stops before the request and lists unresolved IDs; a missing key fails with an explicit reason; the key never appears in output files | AC-1, guardrail: hosted model only with secrets kept out of run files | `tests/test_fixes.py` |
| E5 | Best passage per document | A hybrid ranking of units from documents A, A, B, C, A, D… with 25 documents | Exactly one unit per document, the first in rank order, up to 20 documents, and passage text is not cut below 256 tokens at the 320 cap | AC-2 | `tests/test_fixes.py` |
| E6 | Flat ranker training scope | Development and holdout questions where only holdout labels would change the model | The trained model is identical with or without holdout labels; the feature matrix has exactly the FR-3 columns; a document without a date gets a missing value | AC-3 | `tests/test_fixes.py` |
| E7 | Paired paraphrase difference | Per-query scores for 5 IDs on both sets, one ID missing from the paraphrased set | The difference uses the 4 shared IDs; identical scores give a zero-width interval | AC-5 | `tests/test_fixes.py` |
| E8 | Baseline reuse | A fixture baseline directory with tiers, splits and card fields | Tier documents and holdout IDs match the baseline; fields come from the card file; no gist or entity step is called | AC-2, AC-4 | `tests/test_fixes.py` |
| E9 | Failed variant | A variant that raises during evaluation | It is a failed cell with type and message; the other variants have results; the report says incomplete | AC-2, spec §7 | `tests/test_fixes.py` |
| E10 | Citations and access across question sets | A restricted source and a public persona, with original and paraphrased questions | Every returned unit verifies against its source and no restricted unit is returned, for both question sets | AC-2, guardrail: cited provenance and access control | `tests/test_fixes.py` |
| E12 | Dense passage probe | A fixture tier and passage sizes 128, 256 and 384 | Three dense rows on the original set only, each recording its size, prefix and an encoder cap of 512; the count of passages cut is recorded and is 0 on the fixture | AC-6 | `tests/test_fixes.py` |
| E13 | Stricter paraphrase rules | Hemanth's three too-close rejects (qst_0479, qst_0226, qst_0220) and his accepted qst_0429 and qst_0048; a question naming "OpenAI Responses v3" and "mini-bundle" | The three are rejected as too_close without a checker call and the two accepted ones are not; the protected names are absent from the avoid list and present in the rewrite prompt as terms to keep | AC-1 | `tests/test_fixes.py` |
| E14 | Review subset | Fixes rows for BM25 and one variant on both sets over IDs q1–q6; decisions accept q1–q3, reject q4; q5–q6 unreviewed | Accepted table uses q1–q3 only, with paired differences against original wording and BM25; unreviewed table uses q5–q6; q4 appears in neither; per-query measurements are unchanged | AC-7 | `tests/test_fixes.py` |
| E11 | Reference run | RFC-0002 run `scale-reference-c3-b8b6da9`, the paraphrase output and the reference host | Every FR-2 variant has 10M and 20M results on both sets; IDs match the baseline; spend stays within US$2 OpenRouter and US$20 host | AC-1, AC-2, AC-5 | Spec §8 steps 1–3 |

## Scenario catalogue (things real users will do that nobody wrote down)
- A question whose shared-word list is empty: rewrite it anyway, record overlap 0 before and after, and place it in the lowest third.
- A rewrite that answers the question instead of rephrasing it: the checker should reject it, and the review sample shows whether it does.
- A gold document that appears in the RFC-0002 tiers but has no card fields: the field-match feature is 0, not missing.
- A rerun into an existing output directory is refused.
