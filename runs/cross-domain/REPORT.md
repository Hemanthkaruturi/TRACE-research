# Cross-domain confirmation: overnight run

**PROVISIONAL until the H1 checks pass** (runs/cross-domain/H1/README.md).

## 1. Answer

Does TRACE pass the cross-domain gate? **no (BM25 stays the default)** (provisional). The frozen rule's outcome: **no default change: BM25 stays.** Title context: dropped. The candidate compared below is S8t; it loses clearly to BM25 in 0 domain-wording pair(s) of 13 scored. The reasons are listed in section 3. The alias graph fails G1 in: BeIR/arguana, LegalBench-RAG, SEC EDGAR 10-K filings.

## 2. Results: BM25 (S1) against the default

Paired gain in evidence recall at 8K, S8t minus S1, 95% interval, questions improved ↑ and worsened ↓. S7t against S1 is listed too (the fallback).

| Domain | Wording | Default − S1 | S7t − S1 |
| --- | --- | --- | --- |
| BeIR/arguana | original | +18.2 [+14.8, +21.6] (92↑ 1↓) | +18.0 [+14.8, +21.4] (91↑ 1↓) |
| Aster 7 v2.1 | original | +2.8 [-4.3, +9.5] (13↑ 7↓) | -5.9 [-13.5, +1.1] (5↑ 14↓) |
| Aster 7 v2.1 | paraphrase | +12.5 [+2.2, +22.9] (19↑ 7↓) | +3.3 [-5.8, +12.2] (12↑ 12↓) |
| EnterpriseRAG-Bench 10M | original | +4.5 [+2.5, +6.7] (22↑ 12↓) | +4.4 [+2.4, +6.7] (22↑ 13↓) |
| EnterpriseRAG-Bench 10M | paraphrase | +22.7 [+8.4, +39.3] (7↑ 1↓) | +22.7 [+8.4, +39.3] (7↑ 1↓) |
| EnterpriseRAG-Bench 20M | blind | +27.9 [+17.6, +39.1] (24↑ 5↓) | +27.9 [+17.6, +39.1] (24↑ 5↓) |
| EnterpriseRAG-Bench 20M | original | +3.3 [+1.3, +5.5] (19↑ 11↓) | +3.3 [+1.2, +5.5] (19↑ 12↓) |
| EnterpriseRAG-Bench 20M | paraphrase | +22.7 [+8.4, +39.3] (7↑ 1↓) | +22.7 [+8.4, +39.3] (7↑ 1↓) |
| LegalBench-RAG | original | +37.5 [+33.5, +41.6] (220↑ 4↓) | +38.5 [+34.5, +42.5] (224↑ 2↓) |
| LegalBench-RAG | paraphrase | +71.4 [+42.9, +92.9] (6↑ 0↓) | +78.6 [+50.0, +100.0] (6↑ 0↓) |
| BeIR/nq | original | +16.2 [+12.9, +19.6] (98↑ 5↓) | +18.7 [+15.3, +22.1] (110↑ 2↓) |
| BeIR/scifact | original | +8.2 [+5.0, +11.7] (33↑ 3↓) | +8.6 [+5.4, +11.9] (33↑ 2↓) |
| BeIR/scifact | paraphrase | +33.3 [+8.3, +58.3] (4↑ 0↓) | +33.3 [+8.3, +58.3] (4↑ 0↓) |

## 3. Component decisions

**no default change: BM25 stays.** Title context: dropped.
- title context loses clearly: S1t against S1 in Aster 7 v2.1 (paraphrase)
- the alias graph loses clearly in BeIR/nq
- the alias graph failed G1 in BeIR/arguana, LegalBench-RAG, SEC EDGAR 10-K filings
- S8t's p95 391 ms is over 300
- indexing at $0.053 per 1M tokens is over the limit
- indexing at $0.053 per 1M tokens is over the limit
- S8t average gain over BM25: +13.0 [+11.5, +14.5]
- S7t average gain over BM25: +12.2 [+10.7, +13.7]
- Wins kept after Holm: BeIR/arguana (original), EnterpriseRAG-Bench 10M (original), EnterpriseRAG-Bench 20M (blind), EnterpriseRAG-Bench 20M (original), LegalBench-RAG (original), LegalBench-RAG (paraphrase), BeIR/nq (original), BeIR/scifact (original), EnterpriseRAG-Bench 20M (paraphrase), EnterpriseRAG-Bench 10M (paraphrase), BeIR/scifact (paraphrase), Aster 7 v2.1 (paraphrase).

G1 alias precision (Opus, provisional):

Sampled precision, rated by Opus in two passes, provisional until H1's check (G1 passes at 45 of 50):

| Domain | Precision | G1 | By kind |
| --- | --- | --- | --- |
| Aster 7 v2.1 | 12 of 12 (100%) | pass | codename 12 of 12 (100%) |
| BeIR/arguana | 43 of 50 (86%) | fail | person 19 of 26 (73%); short form 24 of 24 (100%) |
| BeIR/nq | 46 of 50 (92%) | pass | also known as 2 of 2 (100%); definition 1 of 1 (100%); person 18 of 22 (82%); short form 25 of 25 (100%) |
| BeIR/scifact | 47 of 50 (94%) | pass | also known as 6 of 8 (75%); short form 41 of 42 (98%) |
| English Wikinews | 45 of 50 (90%) | pass | person 38 of 43 (88%); short form 7 of 7 (100%) |
| EnterpriseRAG-Bench 20M | 49 of 50 (98%) | pass | person 21 of 22 (95%); short form 28 of 28 (100%) |
| LegalBench-RAG | 38 of 50 (76%) | fail | also known as 1 of 1 (100%); definition 25 of 35 (71%); person 0 of 1 (0%); short form 12 of 13 (92%) |
| SEC EDGAR 10-K filings | 44 of 50 (88%) | fail | also known as 1 of 2 (50%); definition 14 of 19 (74%); person 2 of 2 (100%); short form 26 of 26 (100%); ticker 1 of 1 (100%) |

Title context, S8t − S8:

- BeIR/arguana (original): +2.8 [+1.4, +4.4] (14↑ 0↓)
- Aster 7 v2.1 (original): -0.6 [-5.9, +5.3] (4↑ 8↓)
- Aster 7 v2.1 (paraphrase): -5.1 [-12.4, +1.6] (7↑ 12↓)
- EnterpriseRAG-Bench 10M (original): +0.7 [-0.4, +1.8] (8↑ 10↓)
- EnterpriseRAG-Bench 10M (paraphrase): -3.6 [-14.3, +7.1] (1↑ 2↓)
- EnterpriseRAG-Bench 20M (blind): +21.6 [+13.9, +30.1] (24↑ 1↓)
- EnterpriseRAG-Bench 20M (original): +0.5 [-1.0, +2.1] (11↑ 11↓)
- EnterpriseRAG-Bench 20M (paraphrase): +3.1 [-8.2, +14.3] (2↑ 2↓)
- LegalBench-RAG (original): +24.5 [+20.9, +28.1] (152↑ 4↓)
- LegalBench-RAG (paraphrase): +50.0 [+14.3, +85.7] (4↑ 0↓)
- BeIR/nq (original): +5.2 [+3.2, +7.3] (35↑ 3↓)
- BeIR/scifact (original): -0.5 [-1.7, +0.6] (1↑ 4↓)
- BeIR/scifact (paraphrase): +0.0 [+0.0, +0.0] (0↑ 0↓)

## 4. Cost and speed

- Indexing: the T013 GPU runs (L4, $0.736/h as recorded in runs/gpu-cost-f262156). Tonight's pools reused those vectors and embedded only the units the fix round changed.
- Tonight's GCP: the L4 (about 2.3 h) and the c3-highcpu-22 (about 1.7 h), roughly $4. The estimated total GCP spend for the stage is about $17, under the $25 limit. Both VMs were deleted at 04:38 IST.
- Opus grading through Claude Code: 92 sessions, $24.58 at API-equivalent rates, charged to the Claude plan, not billed.
- OpenRouter (open-weight paraphrases): $0.02.
- Latency is measured on the c3 (reference host); p95 for queries up to 64 tokens is in report.md §4.

Query latency on the c3 by length band:

- BeIR/arguana, S1: 33–128: p95 1 ms (n=50); >128: p95 2 ms (n=450)
- Aster 7 v2.1, S1: ≤32: p95 0 ms (n=56)
- EnterpriseRAG-Bench 10M, S1: ≤32: p95 2 ms (n=162); 33–128: p95 2 ms (n=237)
- EnterpriseRAG-Bench 20M, S1: ≤32: p95 3 ms (n=162); 33–128: p95 4 ms (n=237)
- LegalBench-RAG, S1: ≤32: p95 3 ms (n=279); 33–128: p95 3 ms (n=221)
- BeIR/nq, S1: ≤32: p95 4 ms (n=500)
- BeIR/scifact, S1: ≤32: p95 1 ms (n=273); 33–128: p95 1 ms (n=27)
- BeIR/arguana, S8t: 33–128: p95 247 ms (n=50); >128: p95 402 ms (n=450)
- Aster 7 v2.1, S8t: ≤32: p95 141 ms (n=56)
- EnterpriseRAG-Bench 10M, S8t: ≤32: p95 153 ms (n=162); 33–128: p95 190 ms (n=237)
- EnterpriseRAG-Bench 20M, S8t: ≤32: p95 153 ms (n=162); 33–128: p95 193 ms (n=237)
- LegalBench-RAG, S8t: ≤32: p95 192 ms (n=279); 33–128: p95 208 ms (n=221)
- BeIR/nq, S8t: ≤32: p95 391 ms (n=500)
- BeIR/scifact, S8t: ≤32: p95 152 ms (n=273); 33–128: p95 168 ms (n=27)

## 5. Integrity

| Domain | System | Citations checked | Invalid | Access control |
| --- | --- | ---: | ---: | --- |
| BeIR/arguana | S1 | 18578 | 0 | not applicable: no permissions |
| BeIR/arguana | S1t | 18863 | 0 | not applicable: no permissions |
| BeIR/arguana | S7t | 20427 | 0 | not applicable: no permissions |
| BeIR/arguana | S8 | 20101 | 0 | not applicable: no permissions |
| BeIR/arguana | S8t | 20408 | 0 | not applicable: no permissions |
| BeIR/arguana | C1 | 18578 | 0 | not applicable: no permissions |
| Aster 7 v2.1 | S1 | 6448 | 0 | 0 unauthorised of 4,841 units over 168 persona queries |
| Aster 7 v2.1 | S1t | 7431 | 0 | 0 unauthorised of 7,709 units over 168 persona queries |
| Aster 7 v2.1 | S7t | 6889 | 0 | 0 unauthorised of 8,145 units over 168 persona queries |
| Aster 7 v2.1 | S8 | 6771 | 0 | 0 unauthorised of 4,468 units over 168 persona queries |
| Aster 7 v2.1 | S8t | 7234 | 0 | 0 unauthorised of 8,577 units over 168 persona queries |
| Aster 7 v2.1 | C1 | 1795 | 0 | 0 unauthorised of 3,548 units over 168 persona queries |
| Aster 7 v2.1 | S1 | 5836 | 0 | 0 unauthorised of 4,930 units over 168 persona queries |
| Aster 7 v2.1 | S1t | 6512 | 0 | 0 unauthorised of 6,988 units over 168 persona queries |
| Aster 7 v2.1 | S7t | 6307 | 0 | 0 unauthorised of 7,758 units over 168 persona queries |
| Aster 7 v2.1 | S8 | 6547 | 0 | 0 unauthorised of 4,566 units over 168 persona queries |
| Aster 7 v2.1 | S8t | 6670 | 0 | 0 unauthorised of 8,064 units over 168 persona queries |
| Aster 7 v2.1 | C1 | 1780 | 0 | 0 unauthorised of 3,465 units over 168 persona queries |
| EnterpriseRAG-Bench 10M | S1 | 14049 | 0 | 0 unauthorised of 31,707 units over 1,197 persona queries |
| EnterpriseRAG-Bench 10M | S1t | 14164 | 0 | 0 unauthorised of 31,611 units over 1,197 persona queries |
| EnterpriseRAG-Bench 10M | S7t | 14391 | 0 | 0 unauthorised of 32,357 units over 1,197 persona queries |
| EnterpriseRAG-Bench 10M | S8 | 14166 | 0 | 0 unauthorised of 32,359 units over 1,197 persona queries |
| EnterpriseRAG-Bench 10M | S8t | 14388 | 0 | 0 unauthorised of 32,354 units over 1,197 persona queries |
| EnterpriseRAG-Bench 10M | C1 | 12501 | 0 | 0 unauthorised of 29,975 units over 1,197 persona queries |
| EnterpriseRAG-Bench 10M | S1 | 971 | 0 | 0 unauthorised of 2,424 units over 84 persona queries |
| EnterpriseRAG-Bench 10M | S1t | 976 | 0 | 0 unauthorised of 2,407 units over 84 persona queries |
| EnterpriseRAG-Bench 10M | S7t | 994 | 0 | 0 unauthorised of 2,340 units over 84 persona queries |
| EnterpriseRAG-Bench 10M | S8 | 989 | 0 | 0 unauthorised of 2,383 units over 84 persona queries |
| EnterpriseRAG-Bench 10M | S8t | 994 | 0 | 0 unauthorised of 2,340 units over 84 persona queries |
| EnterpriseRAG-Bench 10M | C1 | 872 | 0 | 0 unauthorised of 2,277 units over 84 persona queries |
| EnterpriseRAG-Bench 20M | S1 | 1013 | 0 | 0 unauthorised of 2,101 units over 90 persona queries |
| EnterpriseRAG-Bench 20M | S1t | 1019 | 0 | 0 unauthorised of 2,036 units over 90 persona queries |
| EnterpriseRAG-Bench 20M | S7t | 1025 | 0 | 0 unauthorised of 2,202 units over 90 persona queries |
| EnterpriseRAG-Bench 20M | S8 | 1009 | 0 | 0 unauthorised of 2,230 units over 90 persona queries |
| EnterpriseRAG-Bench 20M | S8t | 1025 | 0 | 0 unauthorised of 2,208 units over 90 persona queries |
| EnterpriseRAG-Bench 20M | C1 | 940 | 0 | 0 unauthorised of 1,979 units over 90 persona queries |
| EnterpriseRAG-Bench 20M | S1 | 14006 | 0 | 0 unauthorised of 31,572 units over 1,197 persona queries |
| EnterpriseRAG-Bench 20M | S1t | 14145 | 0 | 0 unauthorised of 31,566 units over 1,197 persona queries |
| EnterpriseRAG-Bench 20M | S7t | 14329 | 0 | 0 unauthorised of 32,102 units over 1,197 persona queries |
| EnterpriseRAG-Bench 20M | S8 | 14100 | 0 | 0 unauthorised of 32,101 units over 1,197 persona queries |
| EnterpriseRAG-Bench 20M | S8t | 14328 | 0 | 0 unauthorised of 32,078 units over 1,197 persona queries |
| EnterpriseRAG-Bench 20M | C1 | 12487 | 0 | 0 unauthorised of 29,760 units over 1,197 persona queries |
| EnterpriseRAG-Bench 20M | S1 | 972 | 0 | 0 unauthorised of 2,401 units over 84 persona queries |
| EnterpriseRAG-Bench 20M | S1t | 972 | 0 | 0 unauthorised of 2,397 units over 84 persona queries |
| EnterpriseRAG-Bench 20M | S7t | 990 | 0 | 0 unauthorised of 2,375 units over 84 persona queries |
| EnterpriseRAG-Bench 20M | S8 | 992 | 0 | 0 unauthorised of 2,379 units over 84 persona queries |
| EnterpriseRAG-Bench 20M | S8t | 990 | 0 | 0 unauthorised of 2,375 units over 84 persona queries |
| EnterpriseRAG-Bench 20M | C1 | 873 | 0 | 0 unauthorised of 2,258 units over 84 persona queries |
| LegalBench-RAG | S1 | 18375 | 0 | not applicable: no permissions |
| LegalBench-RAG | S1t | 24760 | 0 | not applicable: no permissions |
| LegalBench-RAG | S7t | 23323 | 0 | not applicable: no permissions |
| LegalBench-RAG | S8 | 18795 | 0 | not applicable: no permissions |
| LegalBench-RAG | S8t | 22863 | 0 | not applicable: no permissions |
| LegalBench-RAG | C1 | 15560 | 0 | not applicable: no permissions |
| LegalBench-RAG | S1 | 260 | 0 | not applicable: no permissions |
| LegalBench-RAG | S1t | 637 | 0 | not applicable: no permissions |
| LegalBench-RAG | S7t | 534 | 0 | not applicable: no permissions |
| LegalBench-RAG | S8 | 267 | 0 | not applicable: no permissions |
| LegalBench-RAG | S8t | 523 | 0 | not applicable: no permissions |
| LegalBench-RAG | C1 | 217 | 0 | not applicable: no permissions |
| BeIR/nq | S1 | 35925 | 0 | not applicable: no permissions |
| BeIR/nq | S1t | 37346 | 0 | not applicable: no permissions |
| BeIR/nq | S7t | 35879 | 0 | not applicable: no permissions |
| BeIR/nq | S8 | 36725 | 0 | not applicable: no permissions |
| BeIR/nq | S8t | 36793 | 0 | not applicable: no permissions |
| BeIR/nq | C1 | 35921 | 0 | not applicable: no permissions |
| BeIR/scifact | S1 | 11195 | 0 | not applicable: no permissions |
| BeIR/scifact | S1t | 11545 | 0 | not applicable: no permissions |
| BeIR/scifact | S7t | 11930 | 0 | not applicable: no permissions |
| BeIR/scifact | S8 | 11487 | 0 | not applicable: no permissions |
| BeIR/scifact | S8t | 11924 | 0 | not applicable: no permissions |
| BeIR/scifact | C1 | 11195 | 0 | not applicable: no permissions |
| BeIR/scifact | S1 | 461 | 0 | not applicable: no permissions |
| BeIR/scifact | S1t | 460 | 0 | not applicable: no permissions |
| BeIR/scifact | S7t | 485 | 0 | not applicable: no permissions |
| BeIR/scifact | S8 | 479 | 0 | not applicable: no permissions |
| BeIR/scifact | S8t | 485 | 0 | not applicable: no permissions |
| BeIR/scifact | C1 | 461 | 0 | not applicable: no permissions |
- Every scored run carries frozen=True: True. Code commits: {'2e35235': 6, '0d41b59': 7}. The freeze check passed on both hosts before every run.
- Grading isolation: 92 of 92 Opus sessions recorded an empty tool list, no MCP servers and model claude-opus-5-5. A session showing anything else is refused by code.
- Blind questions were frozen with hashes before any pool existed. Pools were built by code, and no ranking was written or read. ERB 20M's labels were frozen with a hash before scoring.
- c3 results came back as an archive with sha256 9072b7bf… and GPU records with cfa2b785…, both matched on each end.
- Pre-fix Wikinews pools that reached the shared path were set aside unread (runs/discarded/). See section 7.

## 6. Missing or excluded

- English Wikinews and SEC EDGAR 10-K filings: not scored. They have only blind questions, and labelling was stopped to stay within the Claude plan's usage (Wikinews 3 of 40 labelled; SEC not labelled). Their pools are built, hashed and kept, and labelling can resume.
- LegalBench-RAG blind questions: 14 of 30 labelled, not frozen or scored. LegalBench is scored on its original and paraphrase questions.
- SciFact blind questions: not labelled (the brief's cut order). SciFact is scored on its original and paraphrase questions.
- ArguAna and NQ have no paraphrase set. ERB 10M and ERB 20M use the T013 paraphrases.
- Unanswerable in pool: ERB 20M blind, 0 of 30.
- Not done: the H1 checks (the packet is in H1/). Every Opus judgement here is provisional until they pass.

## 7. Autonomous decisions

- 02:15 — The RFC-0006 and spec 005 edits for the grading details carry Hemanth's written approval ("Approved; move the freeze, with these additions") and the overnight brief. The formal `groundwork approve` sign-off can only be given by Hemanth, so it was not run. The freeze is moved on the written approval, and every result is provisional until the sign-off and the H1 checks. Rule: brief §1 (never wait) and §2.2.
- 02:15 — Where the brief's wording differs from the frozen decision rule (the latency length bands, and "wins on average across domains"), the frozen rule decides the verdict and the brief's figures are reported beside it. Rule: brief §8 ("apply exactly as frozen").
- 02:20 — L4 VM memondemand-gpu-l4 started (g2-standard-8, asia-south1-c) with a 3-hour self-delete. GCP spend before it: about $13 by the session tally (no billing export is readable from here). Rule: §1.4.
- 02:21 — G1 (Opus, provisional): LegalBench-RAG 27/50, BeIR/arguana 44/50 and Aster 7 v2.1 9/12 fail; NQ, SciFact and ERB 20M pass. Starting the one allowed fix round (60-minute box), designed from the failing sheets only. Rule: §5.4.
- 02:22 — Wikimedia now answers 403 to the dump download. The copy fetched on 2026-12-19 matches the pinned sha256 (244b5101…), so it was placed in the cache, where the loader verifies it again. Rule: §1.6 (retry once, then work around without changing the data).
- 02:29 — GPU warm-up: Wikinews and LegalBench indexed on the pre-fix code so the post-fix run reuses every unchanged vector; the pools these warm runs write are deleted unread on the VM. Rule: §1.2 (pools by code, unread) and §4.
- 02:31 — G1 fix round: three generic rules from the failing sheets (definitions after 'of' or a closing mark; name suffixes and lowercase common words as surnames; family codenames), committed as a freeze amendment. Projected on the old LegalBench sheet it still fails (about 24 of 35), so LegalBench is expected to stay failing. The spec FR-3 text describing the alias rules is not edited tonight, because that would void the approval; Hemanth to fold the three rules into FR-3. Rule: §5.4.
- 02:31 — Round-1 G1 session records moved to grading/alias-rate-round1 and G1.md kept as G1-round1.md before the fix-round sessions, so no raw output is overwritten. Rule: §1.5.
- 02:31 — SEC drawn and pinned: 40 filings from 6,558 companies (A–C 5 each, D–I 4 each, J 1 — its only company), 105 MB, committed with the register pin before any SEC result. Rule: §2.3.
- 02:36 — Laptop upload measured at about 10 MB/s, so the c3 gets the T013 vectors (4.4 GB) straight from the laptop. Rule: §7.1.
- 02:42 — Paraphrases (open-weight pipeline, $0.02 of OpenRouter): SciFact 19 of 40 passed the checker and Opus accepted 12; LegalBench-RAG 15 of 40 passed and Opus accepted 7. Most failures were 'too close' to the original wording. Both miss RFC row 6's target (at most 4 rejects in 40). They are scored as small paraphrase sets and reported as such, with no regeneration, since that would tune the set. Rule: §1.1 and §6.
- 02:47 — Crash fix: drawing the SEC alias sheet crashed in the acronym check on a name with no capital initial; it now returns no fit (no result can change). Committed before any SEC index or score. Rule: §1.6 and the freeze's crash-fix provision.
- 02:48 — G1 after the fix round (Opus, provisional): passes in Aster 7 v2.1 (12/12), NQ (46/50), SciFact (47/50), ERB 20M (49/50, also used for the 10M tier, a subset of the same corpus) and Wikinews (45/50). Recorded: alias graph fails G1 in LegalBench-RAG (38/50), BeIR/arguana (43/50) and SEC EDGAR 10-K filings (44/50, first drawn after the fix round). No second fix round; S8 and S8t are still scored there. Rule: §5.4.
- 02:56 — GPU session on the amended code started (pools for ERB 20M, LegalBench, Wikinews, SciFact, SEC; then index-only runs for ERB 10M, ArguAna, Aster and NQ, their scores deleted unread). It runs beside the Wikinews warm-up and stops the warm-up's LegalBench step. The VM gets a .env holding only the EDGAR User-Agent, for the SEC downloads. Rule: §4.
- 02:56 — c3 reference host memondemand-ref-c3 (c3-highcpu-22) started with a 3-hour self-delete. Tonight's GCP so far: the L4 (about $1/h) and the c3 (about $1.1/h); estimated total spend stays near $20 of the $25 limit. Rule: §1.4.
- 02:56 — The ERB 20M pool failed twice on the GPU host: the RFC-0002 baseline inputs were missing there. They were uploaded and the pool rerun beside the LegalBench one (an environment fix, not a code change). Rule: §1.6.
- 02:59 — Scoring started on the c3 (one run at a time, so latency is clean) for the domains whose questions and labels were already frozen: ERB 10M (original, paraphrase), ArguAna, NQ, Aster (original, paraphrase). They use the T013 vectors; units the fix round changed are re-embedded on the c3's CPU. The blind-question domains join only once their labels are frozen. Rule: §2 and §7.
- 03:03 — Added the brief's usage-limit backoff (5, 10, 20 minutes, then give up) to the grading sessions; it was missing. Committed with a freeze move before any label session. Rule: §3.
- 03:03 — The c3 and GPU hosts stay at 2e35235: the only later code change is the grading-session backoff, which no pool or score uses. Rule: §1.1.
- 03:31 — The Wikinews warm-up run (pre-fix code) wrote its pools to the shared grading path, and the fetcher picked them up and began labelling. Labelling was stopped within a minute. Those pools and partial labels were moved unread to runs/discarded/ (kept, never used), and the fetcher waits for the pool built on the amended code. Rule: §1.2 and §1.5.
- 03:31 — Stopped the warm-up's pre-fix LegalBench step before it wrote anything, so only the amended-code pool can reach the LegalBench path. Rule: §1.2.
- 03:40 — ERB 20M blind labels frozen (30 questions, none unanswerable in pool; every session had empty tool and MCP lists). ERB 20M queued on the c3 (original, paraphrase, blind), using the amended-code vectors from its pool run. Rule: §6 and §7.
- 03:43 — Claude plan usage was at 45% (reported by Hemanth, awake). Labelling costs about 42K input tokens per question, and every grading session so far comes to about $20 at API rates, of which labels are $16. To protect the plan for the run itself, the brief's first cut is taken: SEC is not labelled, and so not scored (it has no benchmark questions). Its pool is still built and kept. Rule: §10 cut order.
- 03:44 — Plan usage at 52% (Hemanth). Only 2 label sessions ran since the 45% reading, so the orchestrating session itself is a large share. The brief's next cut is taken: SciFact's blind questions are not labelled. SciFact is still scored on its original and paraphrase questions. Wikinews is kept, as it comes before SciFact in the scoring priority. Rule: §10 cut order.
- 03:46 — Plan usage jumped from 52% to 64% in about 2 minutes, while only about 5 label sessions ran (the LegalBench and Wikinews pools hold long passages). At that rate the remaining 50 sessions would exhaust the plan and stop the run. All labelling was stopped: LegalBench 14 of 30 and Wikinews 3 of 40 are kept as resumable partial files, not frozen and not scored. LegalBench is still scored on its original and paraphrase questions. Wikinews and SEC are reported as not scored. Rule: §1.6 and §10.
- 04:38 — Copied the c3 results (13 scored runs: results, rankings, logs; sha256 9072b7bf… matched on both ends) and the GPU records (pool records, all pools including SEC, discarded pre-fix pools, logs; sha256 cfa2b785… matched) back. Then both VMs were deleted, and none is running. Vector files stayed on the VMs: they can be rebuilt from the frozen code, and the brief keeps raw outputs, frozen samples and ingestion records, all of which came back. Rule: §1.4 and §1.5.
- 04:40 — REPORT.md was written from the 13 scored runs under the frozen rule, with the H1 packet (11 sheets) and README. The h1-packet phase was missing from the CLI's phase list, and was added (no result changes). Rule: §8 and §9.

The full spec 005 report, every section: report.md beside this file.
