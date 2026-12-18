---
id: RFC-0003
title: Retrieval fixes, flat learned ranking and paraphrased questions
status: approved
classification: internal
signoffs_required: 1
approvers: [Hemanth]
requested_by: Hemanth
request_source: Review of the 10M reference results from RFC-0002 (run scale-reference-c3-b8b6da9)
owner: Hemanth
supersedes: []
related_rfcs: [RFC-0002]
author: karuturihemanth@gmail.com
created: 2026-12-18
approved_by: [karuturihemanth@gmail.com]
---

# RFC-0003 — Retrieval fixes, flat learned ranking and paraphrased questions

## 1. Summary
On the 10M tier, BM25 is best or tied on every metric. Two components look misconfigured rather than weak, and the benchmark's questions share many words with their source documents. This RFC changes four things on the 10M and 20M tiers:
- It fixes the reranker's input length and tests a stronger embedder.
- It adds a flat learned ranker over BM25 candidates.
- It removes gists and entity resolution from the default pipeline.
- It reruns every variant on a paraphrased copy of the questions and reports results by word overlap.

The full-corpus run is parked.

## 2. The need
**User scenario:** Hemanth must decide whether anything beyond a BM25 core is worth building. The decision has to rest on fair tests, not on misconfigured components or on questions that suit keyword search.

**Done means:**
- On 10M and 20M, matched results with paired confidence intervals show whether these methods beat BM25, overall and on the low-overlap and paraphrased questions:
  - the fixed reranker
  - the stronger embedder
  - flat learned ranking
- The run reuses RFC-0002's questions, citation rules, budgets and per-query records.

Evidence from the 10M reference run (commit `b8b6da9`, 375 labelled holdout questions):
- **BM25 is near the ceiling.** BM25 recall at the 8K budget is 94.0%. Picking the best variant for each question would give 96.9%.
- **The learned ranker is the one clear win.** LambdaMART adds 36.0 nDCG@10 points [32.5, 39.6] over heuristic routing.
- **Gists and entity resolution add nothing.**
  - Gists change recall@8K by −0.6 [−1.4, +0.1].
  - Entity resolution changes it by −0.2 [−0.9, +0.4].
  - Together they account for most of the 2.3 h build.
- **Dense retrieval indexes complete passages.** It already embeds 256-token passages in full (a 272-token cap including the title). A document is ranked by its best passage. Documents are not cut at 512 tokens. But the encoder's 272-token cap, which must hold the title as well, cuts the end off 33% of 10M passages (3,084 of 9,478 on 1,500 documents, measured 2026-12-18). Small encoders and cut passages may both contribute to the 11–13 point recall deficit, and the passage probe separates them.
- **The reranker sees only part of a passage.** It reads 128 tokens covering query and passage, so it sees under half of each 256-token passage. Its recall rose 0.9 points while nDCG@10 fell 5.9 [−9.1, −2.7], at a 704 ms p95.
- **Word overlap separates the methods.** The questions were split into thirds by the share of their content words found in the gold document:
  - On the lowest third (n=124), BM25 falls to 87.1% recall and 66.1 nDCG@10, against 97.9% and 94.2 on the highest.
  - Hybrid and rerank edge ahead only in that third.
- **The 8 questions every variant misses have correct labels.** All are paraphrases ("animated demo" for "GIF", "isolated network" for "VPC"), so they test vocabulary mismatch and do not indicate label errors.

## 3. Interview record
| # | Question | Answer | Effect |
| --- | --- | --- | --- |
| 1 | Should the 8 questions every method misses be checked for label errors? | Yes. Report the duplicate source IDs to the dataset maintainers as well. | Confirmed. Checked 2026-12-18: labels correct. Hemanth posts the duplicate-ID report. |
| 2 | Should dense retrieval and the reranker be fixed? | Yes, as fixes, not hopes. Score documents by their best passage and rerank the best passage per document, top 20 only. | Tension: dense already scores 256-token passages. The dense change becomes a stronger embedder; the reranker fix stands. |
| 3 | Should gists and entity resolution leave the default pipeline? | Yes. They show no measurable gain and take most of the build time. | Confirmed |
| 4 | Should LambdaMART be tested without the hierarchy? | Yes. Rerank BM25's top 100 using BM25 score, dense score, field matches, source type and recency. | Confirmed |
| 5 | How should the bias towards BM25 be tested? | Slice by question–document word overlap, and rerun on paraphrased questions with shared key terms removed. Also write 50–100 Enron or Apache questions without looking at the documents. | Confirmed for the first two. The blind question set is out of scope (§9). |
| 6 | Should the full corpus run now? | No. Park it and run it later. | Out of scope (§9) |
| 8 | Are the paraphrases good enough to score? | No. Hemanth rejected 17 of 40 sampled rewrites that the checker passed: 9 swapped a concept, 5 added, lost or renamed something, 3 reused most of the original wording. Results on them are provisional. Tighten the check, regenerate, and review a fresh 40, aiming for at most 4 rejects. | Confirmed 2026-12-18; amends §4 |
| 7 | What did the dense fix change, given that dense already scores 256-token passages? | Nothing about the passages; only a larger embedder is added. Before spending more on dense, compare a few passage sizes and add the title and source to each passage. | Confirmed 2026-12-18; amends §4 |

### Read-back
- **Confirmed:**
  - Change the reranker's input and top-K.
  - Test a stronger embedder.
  - Add flat LambdaMART over BM25's top 100.
  - Remove gists and entity resolution from the default pipeline, keeping them as recorded ablations from RFC-0002.
  - Add a word-overlap slice to every report.
  - Rerun on paraphrased questions.
  - All of this is limited to the 10M and 20M tiers.
- **Tensions:** The reviewer's dense diagnosis assumed documents were cut at 512 tokens. They are not: passages are embedded in full. The stronger embedder replaces that fix.
- **Open decisions:** None.
- **Docs to update after approval:** ARCHITECTURE.md (new variants and the paraphrase stage), CODEMAP.md, `.env.example` (unchanged key), and the specs README.

## 4. Proposal
- **Default pipeline.** BM25 retrieval followed by a learned ranker. Gists and entity resolution no longer run by default, and the reference run needs no gist server. Routing cards carry fields only. RFC-0002's gist and entity ablations remain the record of their effect.
- **Fixed reranker.**
  - It reads the query plus a whole passage, the best passage of each candidate document, for the top 20 documents only.
  - It is reported next to the RFC-0002 setting, with the latency of each.
  - It is kept only if it gains at least three nDCG@10 points over its input ranking while adding under 60 ms at p95, the FR-5 rule from RFC-0002.
- **Stronger embedder.**
  - Qwen3-Embedding-0.6B, already licence-checked under RFC-0002, runs as dense and hybrid variants on 10M and 20M.
  - It is reported with build time, $ per 1M indexed tokens, and query p95.
  - bge-micro stays the cheap reference. Granite is dropped because it showed no gain over bge-micro.
- **Dense passage probe (10M only).**
  - bge-micro dense retrieval runs with 128-, 256- and 384-token passages, each prefixed with the document's title and source type. The encoder reads each passage in full: its cap is the passage size plus room for the prefix, within bge-micro's 512-token limit.
  - A fourth probe, 256-token passages with the title only and no cut, separates the effect of the cut-off from that of adding the source.
  - The RFC-0002 setting (256-token passages with the title only, cut at 272 tokens) is the control. The report shows each probe's difference from it, and the share of passages longer than their encoder cap, which should be zero.
  - Probes use the original questions only and are not selected for any later variant.
- **Flat learned ranker.**
  - LambdaMART reranks BM25's top 100 candidates with these features:
    - BM25 score
    - dense score
    - word overlap
    - field matches from the routing-card fields
    - source type
    - recency, where a date was extracted
  - It trains only on the 94 labelled questions of the original 100-question sample, as in RFC-0002, and is scored on the fresh holdout.
  - It is reported against BM25 and against the routing-card LambdaMART.
- **Paraphrased questions.**
  - An open-licence model on OpenRouter rewrites each of the 400 holdout questions. It is given the question and the words it shares with its gold documents, but never the documents.
  - It must keep verbatim every product, feature, API and project name, every date and number, and every constraint such as scope or "default". It avoids the other shared words.
  - A second model checks each rewrite against the original question and gold answer. It rejects a rewrite that swaps a domain term for a different concept, changes a name, or adds or drops a constraint.
  - A rewrite is also rejected automatically when too many of its content words, names, numbers and dates aside, repeat the original question. The threshold is calibrated on Hemanth's 40 review decisions and recorded in the plan.
  - Hemanth reviews a fresh random sample of 40 passed rewrites. If more than 4 are rejected, paraphrased results are reported as provisional.
  - Every variant runs on both the original and paraphrased questions, with paired intervals between the two. The first paraphrase set is kept as a superseded record, not scored.
- **Overlap slice.** Every report splits the labelled questions into thirds by shared content-word fraction, using fixed cut points from the original questions, and shows recall and nDCG for each third.

## 5. Alternatives considered
- **Run the full corpus now.** This tests scale, where methods may separate, but costs roughly US$60–80 and does not fix the misconfigurations it would measure. Parked by Hemanth.
- **Chunk documents for dense retrieval.** They are already scored by their best 256-token passage, so this change would measure nothing new.
- **Keep gists by default and tune the gist prompt.** No measured gain justifies the build cost. Tuning can return as a separate experiment if a gist-shaped need appears.
- **Paraphrase with the gold document visible.** The rewriter could copy the document's wording back in. Withholding the documents keeps the vocabulary gap honest.

## 6. Risks and objections
- **Paraphrases can change meaning or drop required constraints.** The model check against the gold answer and Hemanth's 40-question review guard this, and failed rewrites are reported, not silently dropped.
- **The paraphrase model may be the same family as a teacher model.** Rewrites are used only as questions, never as teacher outputs or training data.
- **The flat ranker could overfit.** It trains on only 94 labelled development questions. Its features stay few, the training set is fixed, and it is evaluated only on the holdout.
- **Qwen3-Embedding-0.6B is about 20× larger than Granite.** At 20M tokens its index build may take several hours on the reference host. Build cost is reported, and a variant that exceeds the budget stops without affecting the others.
- **Recency may be uninformative.** The benchmark's documents carry dates mainly inside text, so date extraction coverage is reported with the feature.
- **The 20M reference run from RFC-0002 is still in progress.** This RFC's runs start only after it completes and its results are copied off the host.

## 7. Impact
**Repos touched:** `memondemand`. This extends `specs/002-retrieval-benchmark-scale`, and its run artifacts remain the baseline record.

**Constitution check:**
- Retrieval serving stays CPU-only on the reference host.
- The paraphrase and check models run through OpenRouter on public benchmark text only, with licences verified at pinned revisions and the provider pinned as in RFC-0002.
- Every returned unit keeps its source ID, span and version hash.
- Citation and permission checks run for every variant.

**Cost / performance / security notes:**
- **GCP compute:** on-demand c3-highcpu-22 in asia-south1, capped at US$20 for this RFC. That covers the 10M and 20M reruns, including the Qwen3 index builds. The VM is deleted after results are copied.
- **OpenRouter:** paraphrasing and checking are capped at US$2. This is separate from the US$10 teacher cap and is checked before each request as in RFC-0002.
- **Credentials:** the OpenRouter key is read only from the environment and is never logged or stored.
- **Reporting:** report runtime, memory, index size and cost per variant.

## 8. Cross-repo contract (only if classification is `api`)
N/A, internal.

## 9. Out of scope
- The full-corpus run (about 560M tokens). Parked on 2026-12-18 and to be decided separately with its own budget.
- A question set on Enron or Apache data written without seeing the documents. It needs a person who has not read the corpus, human relevance labels, and a licence review of those corpora.
- Posting the duplicate source-ID report to the dataset maintainers, which Hemanth does.
- Production deployment, and any use of paraphrases or teacher outputs to train product stages.

## 10. Open questions
_None._

## Changes

- 2026-12-18: Dense passage probe and stricter paraphrase rules
- 2026-12-18: Add a dense passage-size and prefix probe on the 10M tier, since the dense fix itself changes no passage
- 2026-12-18: Tighten the paraphrase check after Hemanth rejected 17 of 40 sampled rewrites; regenerate and re-review
- 2026-12-18: The reuse threshold is calibrated on the review decisions rather than fixed at 35%; record that the RFC-0002 dense cap cuts 33% of 10M passages
