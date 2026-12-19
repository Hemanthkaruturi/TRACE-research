# Cross-domain confirmation

## 1. Decision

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


## 2. Paired differences against BM25

Recall at 8,000 tokens minus S1 BM25's, in points, with a 95% interval over 10,000 resamples and the questions improved and worsened.

| Domain | Wording | S1t | S7t | S8 | S8t | C1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BeIR/arguana | original | +4.8 [+2.8, +6.8] (26↑ 2↓) | +18.0 [+14.8, +21.4] (91↑ 1↓) | +15.4 [+12.2, +18.6] (79↑ 2↓) | +18.2 [+14.8, +21.6] (92↑ 1↓) | +0.0 [+0.0, +0.0] (0↑ 0↓) |
| Aster 7 v2.1 | original | -0.4 [-3.6, +3.1] (2↑ 4↓) | -5.9 [-13.5, +1.1] (5↑ 14↓) | +3.4 [-4.0, +10.0] (12↑ 3↓) | +2.8 [-4.3, +9.5] (13↑ 7↓) | -0.6 [-5.3, +4.1] (5↑ 6↓) |
| Aster 7 v2.1 | paraphrase | -7.1 [-13.5, -1.7] (1↑ 10↓) | +3.3 [-5.8, +12.2] (12↑ 12↓) | +17.6 [+9.3, +26.2] (20↑ 3↓) | +12.5 [+2.2, +22.9] (19↑ 7↓) | -3.7 [-9.9, +3.0] (3↑ 11↓) |
| EnterpriseRAG-Bench 10M | original | +1.4 [+0.1, +2.8] (10↑ 5↓) | +4.4 [+2.4, +6.7] (22↑ 13↓) | +3.8 [+1.8, +6.1] (20↑ 10↓) | +4.5 [+2.5, +6.7] (22↑ 12↓) | +1.2 [-0.1, +2.6] (8↑ 4↓) |
| EnterpriseRAG-Bench 10M | paraphrase | +0.0 [-10.7, +10.7] (1↑ 1↓) | +22.7 [+8.4, +39.3] (7↑ 1↓) | +26.3 [+10.7, +42.9] (8↑ 1↓) | +22.7 [+8.4, +39.3] (7↑ 1↓) | +3.1 [-1.5, +10.7] (1↑ 1↓) |
| EnterpriseRAG-Bench 20M | blind | +20.0 [+11.2, +29.8] (20↑ 5↓) | +27.9 [+17.6, +39.1] (24↑ 5↓) | +6.3 [+0.1, +12.8] (15↑ 10↓) | +27.9 [+17.6, +39.1] (24↑ 5↓) | +1.5 [-1.0, +4.5] (7↑ 6↓) |
| EnterpriseRAG-Bench 20M | original | +1.6 [+0.6, +2.8] (10↑ 1↓) | +3.3 [+1.2, +5.5] (19↑ 12↓) | +2.8 [+0.8, +4.9] (17↑ 12↓) | +3.3 [+1.3, +5.5] (19↑ 11↓) | +1.0 [-0.5, +2.6] (10↑ 6↓) |
| EnterpriseRAG-Bench 20M | paraphrase | +3.1 [-1.5, +10.7] (1↑ 1↓) | +22.7 [+8.4, +39.3] (7↑ 1↓) | +19.6 [+7.1, +33.9] (6↑ 0↓) | +22.7 [+8.4, +39.3] (7↑ 1↓) | +6.6 [-1.0, +17.3] (2↑ 1↓) |
| LegalBench-RAG | original | +22.3 [+18.9, +25.7] (136↑ 0↓) | +38.5 [+34.5, +42.5] (224↑ 2↓) | +13.0 [+10.0, +16.2] (84↑ 11↓) | +37.5 [+33.5, +41.6] (220↑ 4↓) | +3.8 [+0.9, +6.7] (50↑ 29↓) |
| LegalBench-RAG | paraphrase | +28.6 [+0.0, +57.1] (2↑ 0↓) | +78.6 [+50.0, +100.0] (6↑ 0↓) | +21.4 [+0.0, +50.0] (2↑ 0↓) | +71.4 [+42.9, +92.9] (6↑ 0↓) | +0.0 [+0.0, +0.0] (0↑ 0↓) |
| BeIR/nq | original | +10.4 [+7.7, +13.2] (62↑ 3↓) | +18.7 [+15.3, +22.1] (110↑ 2↓) | +11.0 [+8.1, +14.0] (68↑ 6↓) | +16.2 [+12.9, +19.6] (98↑ 5↓) | +0.0 [+0.0, +0.0] (0↑ 0↓) |
| BeIR/scifact | original | +2.1 [+0.2, +4.2] (10↑ 2↓) | +8.6 [+5.4, +11.9] (33↑ 2↓) | +8.7 [+5.3, +12.2] (35↑ 3↓) | +8.2 [+5.0, +11.7] (33↑ 3↓) | +0.0 [+0.0, +0.0] (0↑ 0↓) |
| BeIR/scifact | paraphrase | +0.0 [+0.0, +0.0] (0↑ 0↓) | +33.3 [+8.3, +58.3] (4↑ 0↓) | +33.3 [+8.3, +58.3] (4↑ 0↓) | +33.3 [+8.3, +58.3] (4↑ 0↓) | +0.0 [+0.0, +0.0] (0↑ 0↓) |

Title context on S8 (rule 3):

- S8t − S8 (title context) in BeIR/arguana (original): +2.8 [+1.4, +4.4] (14↑ 0↓)
- S8t − S8 (title context) in Aster 7 v2.1 (original): -0.6 [-5.9, +5.3] (4↑ 8↓)
- S8t − S8 (title context) in Aster 7 v2.1 (paraphrase): -5.1 [-12.4, +1.6] (7↑ 12↓)
- S8t − S8 (title context) in EnterpriseRAG-Bench 10M (original): +0.7 [-0.4, +1.8] (8↑ 10↓)
- S8t − S8 (title context) in EnterpriseRAG-Bench 10M (paraphrase): -3.6 [-14.3, +7.1] (1↑ 2↓)
- S8t − S8 (title context) in EnterpriseRAG-Bench 20M (blind): +21.6 [+13.9, +30.1] (24↑ 1↓)
- S8t − S8 (title context) in EnterpriseRAG-Bench 20M (original): +0.5 [-1.0, +2.1] (11↑ 11↓)
- S8t − S8 (title context) in EnterpriseRAG-Bench 20M (paraphrase): +3.1 [-8.2, +14.3] (2↑ 2↓)
- S8t − S8 (title context) in LegalBench-RAG (original): +24.5 [+20.9, +28.1] (152↑ 4↓)
- S8t − S8 (title context) in LegalBench-RAG (paraphrase): +50.0 [+14.3, +85.7] (4↑ 0↓)
- S8t − S8 (title context) in BeIR/nq (original): +5.2 [+3.2, +7.3] (35↑ 3↓)
- S8t − S8 (title context) in BeIR/scifact (original): -0.5 [-1.7, +0.6] (1↑ 4↓)
- S8t − S8 (title context) in BeIR/scifact (paraphrase): +0.0 [+0.0, +0.0] (0↑ 0↓)

## 3. Alias graph

| Domain | Wording | Aliases by kind | Ambiguous | Lineage | S8t − S7t |
| --- | --- | --- | ---: | ---: | ---: |
| BeIR/arguana | original | also known as 3, person 180, short form 104 | 5 | 0 | +0.2 [+0.0, +0.6] (1↑ 0↓) |
| Aster 7 v2.1 | original | codename 12 | 0 | 0 | +8.8 [+2.8, +15.3] (14↑ 3↓) |
| Aster 7 v2.1 | paraphrase | codename 12 | 0 | 0 | +9.2 [+3.5, +15.6] (12↑ 1↓) |
| EnterpriseRAG-Bench 10M | original | definition 1, person 61, short form 103 | 9 | 0 | +0.1 [+0.0, +0.2] (2↑ 0↓) |
| EnterpriseRAG-Bench 10M | paraphrase | definition 1, person 61, short form 103 | 9 | 0 | +0.0 [+0.0, +0.0] (0↑ 0↓) |
| EnterpriseRAG-Bench 20M | blind | also known as 1, definition 2, person 107, short form 173 | 17 | 0 | +0.0 [+0.0, +0.0] (0↑ 0↓) |
| EnterpriseRAG-Bench 20M | original | also known as 1, definition 2, person 107, short form 173 | 17 | 0 | +0.0 [-0.1, +0.2] (2↑ 1↓) |
| EnterpriseRAG-Bench 20M | paraphrase | also known as 1, definition 2, person 107, short form 173 | 17 | 0 | +0.0 [+0.0, +0.0] (0↑ 0↓) |
| LegalBench-RAG | original | also known as 47, definition 1399, person 100, short form 734, ticker 4 | 65 | 4 | -1.0 [-2.7, +0.7] (12↑ 21↓) |
| LegalBench-RAG | paraphrase | also known as 47, definition 1399, person 100, short form 734, ticker 4 | 65 | 4 | -7.1 [-21.4, +0.0] (0↑ 1↓) |
| BeIR/nq | original | also known as 422, definition 249, person 3946, short form 3448 | 428 | 8 | -2.5 [-3.8, -1.2] (0↑ 15↓) |
| BeIR/scifact | original | also known as 38, definition 1, person 1, short form 181 | 6 | 0 | -0.3 [-1.0, +0.0] (0↑ 1↓) |
| BeIR/scifact | paraphrase | also known as 38, definition 1, person 1, short form 181 | 6 | 0 | +0.0 [+0.0, +0.0] (0↑ 0↓) |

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

## 4. Cost, latency and crowding

| Domain | System | p50 ms | p95 ms | Distinct files | Largest file share | Units |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BeIR/arguana | S1 | 1 | 2 | 36.2 | 4% | 11,011 |
| BeIR/arguana | S1t | 1 | 2 | 36.5 | 5% | 11,011 |
| BeIR/arguana | S7t | 347 | 394 | 38.8 | 5% | 11,011 |
| BeIR/arguana | S8 | 355 | 400 | 38.6 | 5% | 11,011 |
| BeIR/arguana | S8t | 357 | 402 | 38.8 | 5% | 11,011 |
| BeIR/arguana | C1 | 1 | 2 | 36.2 | 4% | 11,011 |
| Aster 7 v2.1 | S1 | 0 | 0 | 17.5 | 23% | 4,055 |
| Aster 7 v2.1 | S1t | 0 | 0 | 14.4 | 27% | 4,055 |
| Aster 7 v2.1 | S7t | 123 | 144 | 11.7 | 27% | 4,055 |
| Aster 7 v2.1 | S8 | 131 | 151 | 18.6 | 20% | 4,055 |
| Aster 7 v2.1 | S8t | 124 | 141 | 13.0 | 25% | 4,055 |
| Aster 7 v2.1 | C1 | 0 | 1 | 16.1 | 19% | 632 |
| Aster 7 v2.1 | S1 | 0 | 0 | 17.3 | 23% | 4,055 |
| Aster 7 v2.1 | S1t | 0 | 0 | 14.0 | 26% | 4,055 |
| Aster 7 v2.1 | S7t | 127 | 143 | 11.6 | 26% | 4,055 |
| Aster 7 v2.1 | S8 | 128 | 139 | 18.7 | 18% | 4,055 |
| Aster 7 v2.1 | S8t | 128 | 145 | 12.8 | 25% | 4,055 |
| Aster 7 v2.1 | C1 | 1 | 1 | 15.2 | 20% | 632 |
| EnterpriseRAG-Bench 10M | S1 | 2 | 2 | 28.4 | 11% | 46,747 |
| EnterpriseRAG-Bench 10M | S1t | 2 | 2 | 25.9 | 14% | 46,747 |
| EnterpriseRAG-Bench 10M | S7t | 148 | 182 | 23.4 | 16% | 46,747 |
| EnterpriseRAG-Bench 10M | S8 | 149 | 182 | 26.7 | 12% | 46,747 |
| EnterpriseRAG-Bench 10M | S8t | 149 | 185 | 23.4 | 16% | 46,747 |
| EnterpriseRAG-Bench 10M | C1 | 2 | 2 | 25.3 | 11% | 42,723 |
| EnterpriseRAG-Bench 10M | S1 | 2 | 2 | 31.9 | 7% | 46,747 |
| EnterpriseRAG-Bench 10M | S1t | 2 | 2 | 30.8 | 9% | 46,747 |
| EnterpriseRAG-Bench 10M | S7t | 144 | 175 | 28.0 | 11% | 46,747 |
| EnterpriseRAG-Bench 10M | S8 | 152 | 174 | 30.5 | 8% | 46,747 |
| EnterpriseRAG-Bench 10M | S8t | 145 | 184 | 28.0 | 11% | 46,747 |
| EnterpriseRAG-Bench 10M | C1 | 2 | 3 | 28.8 | 7% | 42,723 |
| EnterpriseRAG-Bench 20M | S1 | 2 | 3 | 28.2 | 10% | 92,977 |
| EnterpriseRAG-Bench 20M | S1t | 2 | 3 | 23.9 | 18% | 92,977 |
| EnterpriseRAG-Bench 20M | S7t | 143 | 153 | 21.1 | 20% | 92,977 |
| EnterpriseRAG-Bench 20M | S8 | 142 | 157 | 26.5 | 11% | 92,977 |
| EnterpriseRAG-Bench 20M | S8t | 140 | 150 | 21.1 | 20% | 92,977 |
| EnterpriseRAG-Bench 20M | C1 | 3 | 5 | 26.1 | 10% | 85,531 |
| EnterpriseRAG-Bench 20M | S1 | 3 | 3 | 29.2 | 10% | 92,977 |
| EnterpriseRAG-Bench 20M | S1t | 3 | 4 | 26.7 | 13% | 92,977 |
| EnterpriseRAG-Bench 20M | S7t | 151 | 185 | 24.5 | 15% | 92,977 |
| EnterpriseRAG-Bench 20M | S8 | 151 | 188 | 27.6 | 11% | 92,977 |
| EnterpriseRAG-Bench 20M | S8t | 149 | 187 | 24.5 | 15% | 92,977 |
| EnterpriseRAG-Bench 20M | C1 | 3 | 3 | 26.0 | 11% | 85,531 |
| EnterpriseRAG-Bench 20M | S1 | 3 | 4 | 32.6 | 6% | 92,977 |
| EnterpriseRAG-Bench 20M | S1t | 3 | 4 | 31.4 | 8% | 92,977 |
| EnterpriseRAG-Bench 20M | S7t | 146 | 177 | 29.3 | 10% | 92,977 |
| EnterpriseRAG-Bench 20M | S8 | 152 | 172 | 31.6 | 8% | 92,977 |
| EnterpriseRAG-Bench 20M | S8t | 151 | 171 | 29.3 | 10% | 92,977 |
| EnterpriseRAG-Bench 20M | C1 | 3 | 5 | 29.5 | 6% | 85,531 |
| LegalBench-RAG | S1 | 2 | 3 | 18.3 | 39% | 90,339 |
| LegalBench-RAG | S1t | 3 | 3 | 12.0 | 60% | 90,339 |
| LegalBench-RAG | S7t | 147 | 167 | 10.2 | 64% | 90,339 |
| LegalBench-RAG | S8 | 183 | 206 | 17.7 | 41% | 90,339 |
| LegalBench-RAG | S8t | 184 | 203 | 10.3 | 64% | 90,339 |
| LegalBench-RAG | C1 | 2 | 3 | 15.5 | 42% | 63,983 |
| LegalBench-RAG | S1 | 3 | 3 | 18.9 | 32% | 90,339 |
| LegalBench-RAG | S1t | 3 | 3 | 6.4 | 80% | 90,339 |
| LegalBench-RAG | S7t | 134 | 153 | 5.3 | 78% | 90,339 |
| LegalBench-RAG | S8 | 181 | 188 | 17.4 | 42% | 90,339 |
| LegalBench-RAG | S8t | 183 | 187 | 5.1 | 83% | 90,339 |
| LegalBench-RAG | C1 | 3 | 4 | 15.9 | 34% | 63,983 |
| BeIR/nq | S1 | 3 | 4 | 71.5 | 4% | 202,789 |
| BeIR/nq | S1t | 3 | 4 | 74.0 | 4% | 202,789 |
| BeIR/nq | S7t | 131 | 145 | 70.9 | 4% | 202,789 |
| BeIR/nq | S8 | 376 | 391 | 73.0 | 4% | 202,789 |
| BeIR/nq | S8t | 376 | 391 | 72.8 | 4% | 202,789 |
| BeIR/nq | C1 | 3 | 4 | 71.5 | 4% | 202,778 |
| BeIR/scifact | S1 | 1 | 1 | 33.8 | 6% | 8,830 |
| BeIR/scifact | S1t | 1 | 1 | 32.9 | 6% | 8,830 |
| BeIR/scifact | S7t | 132 | 158 | 31.6 | 7% | 8,830 |
| BeIR/scifact | S8 | 131 | 159 | 33.0 | 6% | 8,830 |
| BeIR/scifact | S8t | 136 | 158 | 31.6 | 7% | 8,830 |
| BeIR/scifact | C1 | 1 | 1 | 33.8 | 6% | 8,830 |
| BeIR/scifact | S1 | 1 | 1 | 36.3 | 5% | 8,830 |
| BeIR/scifact | S1t | 1 | 1 | 35.4 | 6% | 8,830 |
| BeIR/scifact | S7t | 133 | 150 | 34.5 | 6% | 8,830 |
| BeIR/scifact | S8 | 138 | 149 | 35.7 | 6% | 8,830 |
| BeIR/scifact | S8t | 135 | 150 | 34.5 | 6% | 8,830 |
| BeIR/scifact | C1 | 1 | 1 | 36.3 | 5% | 8,830 |

Latency by query length in Qwen tokens: p50 / p95 ms (questions). The limit applies to queries up to 64 tokens; longer ones are held to 1000 ms as a warning. Qwen reads at most its 272-token cap of a query, instruction included; BM25 always gets the whole query.

| Domain | System | Bands | p95 up to 64 | p95 over 64 | Queries cut by the cap |
| --- | --- | --- | ---: | ---: | ---: |
| BeIR/arguana | S7t | 33–128: 220 / 247 (50); over 128: 359 / 395 (450) | 182 | 394 | 177 of 500 (35%) |
| BeIR/arguana | S8 | 33–128: 213 / 238 (50); over 128: 369 / 401 (450) | 206 | 401 | 177 of 500 (35%) |
| BeIR/arguana | S8t | 33–128: 216 / 247 (50); over 128: 370 / 402 (450) | 175 | 402 | 177 of 500 (35%) |
| Aster 7 v2.1 | S7t | 1–32: 123 / 144 (56) | 144 | — | 0 of 56 (0%) |
| Aster 7 v2.1 | S8 | 1–32: 131 / 151 (56) | 151 | — | 0 of 56 (0%) |
| Aster 7 v2.1 | S8t | 1–32: 124 / 141 (56) | 141 | — | 0 of 56 (0%) |
| Aster 7 v2.1 | S7t | 1–32: 127 / 143 (56) | 143 | — | 0 of 56 (0%) |
| Aster 7 v2.1 | S8 | 1–32: 128 / 139 (56) | 139 | — | 0 of 56 (0%) |
| Aster 7 v2.1 | S8t | 1–32: 128 / 145 (56) | 145 | — | 0 of 56 (0%) |
| EnterpriseRAG-Bench 10M | S7t | 1–32: 137 / 154 (162); 33–128: 157 / 189 (237) | 175 | 197 | 0 of 399 (0%) |
| EnterpriseRAG-Bench 10M | S8 | 1–32: 137 / 152 (162); 33–128: 159 / 186 (237) | 174 | 197 | 0 of 399 (0%) |
| EnterpriseRAG-Bench 10M | S8t | 1–32: 138 / 153 (162); 33–128: 157 / 190 (237) | 176 | 207 | 0 of 399 (0%) |
| EnterpriseRAG-Bench 10M | S7t | 1–32: 133 / 147 (11); 33–128: 151 / 184 (17) | 159 | 183 | 0 of 28 (0%) |
| EnterpriseRAG-Bench 10M | S8 | 1–32: 135 / 150 (11); 33–128: 159 / 177 (17) | 172 | 188 | 0 of 28 (0%) |
| EnterpriseRAG-Bench 10M | S8t | 1–32: 138 / 147 (11); 33–128: 156 / 187 (17) | 177 | 187 | 0 of 28 (0%) |
| EnterpriseRAG-Bench 20M | S7t | 1–32: 143 / 153 (30) | 153 | — | 0 of 30 (0%) |
| EnterpriseRAG-Bench 20M | S8 | 1–32: 142 / 157 (30) | 157 | — | 0 of 30 (0%) |
| EnterpriseRAG-Bench 20M | S8t | 1–32: 140 / 150 (30) | 150 | — | 0 of 30 (0%) |
| EnterpriseRAG-Bench 20M | S7t | 1–32: 140 / 157 (162); 33–128: 159 / 190 (237) | 177 | 209 | 0 of 399 (0%) |
| EnterpriseRAG-Bench 20M | S8 | 1–32: 138 / 157 (162); 33–128: 162 / 192 (237) | 182 | 209 | 0 of 399 (0%) |
| EnterpriseRAG-Bench 20M | S8t | 1–32: 140 / 153 (162); 33–128: 160 / 193 (237) | 179 | 210 | 0 of 399 (0%) |
| EnterpriseRAG-Bench 20M | S7t | 1–32: 139 / 151 (11); 33–128: 153 / 181 (17) | 171 | 186 | 0 of 28 (0%) |
| EnterpriseRAG-Bench 20M | S8 | 1–32: 137 / 157 (11); 33–128: 158 / 176 (17) | 169 | 188 | 0 of 28 (0%) |
| EnterpriseRAG-Bench 20M | S8t | 1–32: 142 / 151 (11); 33–128: 159 / 178 (17) | 165 | 196 | 0 of 28 (0%) |
| LegalBench-RAG | S7t | 1–32: 143 / 159 (279); 33–128: 152 / 172 (221) | 167 | — | 0 of 500 (0%) |
| LegalBench-RAG | S8 | 1–32: 178 / 192 (279); 33–128: 190 / 210 (221) | 206 | — | 0 of 500 (0%) |
| LegalBench-RAG | S8t | 1–32: 178 / 192 (279); 33–128: 190 / 208 (221) | 203 | — | 0 of 500 (0%) |
| LegalBench-RAG | S7t | 1–32: 134 / 154 (6); 33–128: 143 / 143 (1) | 153 | — | 0 of 7 (0%) |
| LegalBench-RAG | S8 | 1–32: 178 / 185 (6); 33–128: 189 / 189 (1) | 188 | — | 0 of 7 (0%) |
| LegalBench-RAG | S8t | 1–32: 180 / 184 (6); 33–128: 189 / 189 (1) | 187 | — | 0 of 7 (0%) |
| BeIR/nq | S7t | 1–32: 131 / 145 (500) | 145 | — | 0 of 500 (0%) |
| BeIR/nq | S8 | 1–32: 376 / 391 (500) | 391 | — | 0 of 500 (0%) |
| BeIR/nq | S8t | 1–32: 376 / 391 (500) | 391 | — | 0 of 500 (0%) |
| BeIR/scifact | S7t | 1–32: 131 / 149 (273); 33–128: 154 / 174 (27) | 158 | — | 0 of 300 (0%) |
| BeIR/scifact | S8 | 1–32: 129 / 153 (273); 33–128: 153 / 173 (27) | 159 | — | 0 of 300 (0%) |
| BeIR/scifact | S8t | 1–32: 133 / 152 (273); 33–128: 154 / 168 (27) | 158 | — | 0 of 300 (0%) |
| BeIR/scifact | S7t | 1–32: 132 / 145 (11); 33–128: 150 / 150 (1) | 150 | — | 0 of 12 (0%) |
| BeIR/scifact | S8 | 1–32: 136 / 148 (11); 33–128: 149 / 149 (1) | 149 | — | 0 of 12 (0%) |
| BeIR/scifact | S8t | 1–32: 133 / 150 (11); 33–128: 146 / 146 (1) | 150 | — | 0 of 12 (0%) |

- BeIR/arguana, queries on cpu: indexing $0.0329 per 1M tokens on cuda at $0.736/h; wall time 537 s.
- Aster 7 v2.1, queries on cpu: indexing $0.0445 per 1M tokens on cuda at $0.736/h; wall time 25 s.
- Aster 7 v2.1, queries on cpu: indexing $0.0445 per 1M tokens on cuda at $0.736/h; wall time 26 s.
- EnterpriseRAG-Bench 10M, queries on cpu: indexing $0.0247 per 1M tokens on cuda at $0.736/h; wall time 367 s.
- EnterpriseRAG-Bench 10M, queries on cpu: indexing $0.0247 per 1M tokens on cuda at $0.736/h; wall time 161 s.
- EnterpriseRAG-Bench 20M, queries on cpu: indexing $0.0122 per 1M tokens on cuda at $0.736/h; wall time 304 s.
- EnterpriseRAG-Bench 20M, queries on cpu: indexing $0.0122 per 1M tokens on cuda at $0.736/h; wall time 482 s.
- EnterpriseRAG-Bench 20M, queries on cpu: indexing $0.0122 per 1M tokens on cuda at $0.736/h; wall time 304 s.
- LegalBench-RAG, queries on cpu: indexing $0.0294 per 1M tokens on cuda at $0.736/h; wall time 848 s.
- LegalBench-RAG, queries on cpu: indexing $0.0294 per 1M tokens on cuda at $0.736/h; wall time 571 s.
- BeIR/nq, queries on cpu: indexing $0.0531 per 1M tokens on cuda at $0.736/h; wall time 1097 s.
- BeIR/scifact, queries on cpu: indexing $0.0288 per 1M tokens on cuda at $0.736/h; wall time 150 s.
- BeIR/scifact, queries on cpu: indexing $0.0288 per 1M tokens on cuda at $0.736/h; wall time 31 s.

## 5. Failure analysis

**BeIR/arguana**

- S8t found less than S1: 1 (for example test-law-cppshbcjsfm-pro02a)
- S1 found less than S8t: 92 (for example test-culture-ahrtsdlgra-con02a, test-culture-ascidfakhba-con01a)
- both found nothing: 7 (for example test-economy-epehwmrbals-con03a, test-education-pshhghwpba0-pro03a)

**Aster 7 v2.1**

- S8t found less than S1: 7 (for example Q20, Q24)
- S1 found less than S8t: 13 (for example Q01, Q02)
- both found nothing: 0 (for example none)

**Aster 7 v2.1**

- S8t found less than S1: 7 (for example Q08, Q13)
- S1 found less than S8t: 19 (for example Q03, Q04)
- both found nothing: 3 (for example Q24, Q41)

**EnterpriseRAG-Bench 10M**

- S8t found less than S1: 12 (for example qst_0354, qst_0357)
- S1 found less than S8t: 22 (for example qst_0039, qst_0058)
- both found nothing: 33 (for example qst_0043, qst_0184)

**EnterpriseRAG-Bench 10M**

- S8t found less than S1: 1 (for example qst_0448)
- S1 found less than S8t: 7 (for example qst_0113, qst_0120)
- both found nothing: 9 (for example qst_0118, qst_0125)

**EnterpriseRAG-Bench 20M**

- S8t found less than S1: 5 (for example blind-enterpriserag-bench-20m-newcomer-04, blind-enterpriserag-bench-20m-newcomer-06)
- S1 found less than S8t: 24 (for example blind-enterpriserag-bench-20m-newcomer-01, blind-enterpriserag-bench-20m-newcomer-02)
- both found nothing: 0 (for example none)

**EnterpriseRAG-Bench 20M**

- S8t found less than S1: 11 (for example qst_0191, qst_0226)
- S1 found less than S8t: 19 (for example qst_0039, qst_0058)
- both found nothing: 39 (for example qst_0043, qst_0064)

**EnterpriseRAG-Bench 20M**

- S8t found less than S1: 1 (for example qst_0448)
- S1 found less than S8t: 7 (for example qst_0113, qst_0120)
- both found nothing: 10 (for example qst_0118, qst_0125)

**LegalBench-RAG**

- S8t found less than S1: 4 (for example cuad-02212, cuad-02512)
- S1 found less than S8t: 220 (for example contractnli-00106, contractnli-00112)
- both found nothing: 119 (for example contractnli-00001, contractnli-00064)

**LegalBench-RAG**

- S8t found less than S1: 0 (for example none)
- S1 found less than S8t: 6 (for example contractnli-00215, maud-00570)
- both found nothing: 0 (for example none)

**BeIR/nq**

- S8t found less than S1: 5 (for example test1177, test1227)
- S1 found less than S8t: 98 (for example test1004, test1013)
- both found nothing: 15 (for example test1008, test1044)

**BeIR/scifact**

- S8t found less than S1: 3 (for example 1179, 1363)
- S1 found less than S8t: 33 (for example 1049, 1088)
- both found nothing: 22 (for example 1, 1175)

**BeIR/scifact**

- S8t found less than S1: 0 (for example none)
- S1 found less than S8t: 4 (for example 1266, 1270)
- both found nothing: 3 (for example 1362, 421)


## 6. Integrity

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

## 7. Warnings

- Carried: Aster 7 v2.1, S8 with title context against S8, paraphrases at 8K: evidence recall -5.9 [-12.8, 0.4] while current recall rose +5.3 [0.0, 13.2] (runs/product-haystack-v21-1a54f7b-c3).
- Aster 7 v2.1 (original), S7t − S1: -5.9 [-13.5, +1.1] (5↑ 14↓)
- Aster 7 v2.1 (paraphrase), C1 − S1: -3.7 [-9.9, +3.0] (3↑ 11↓)
- Aster 7 v2.1 (paraphrase), S8t − S8: -5.1 [-12.4, +1.6] (7↑ 12↓)
- EnterpriseRAG-Bench 10M (paraphrase), S8t − S8: -3.6 [-14.3, +7.1] (1↑ 2↓)
- LegalBench-RAG (paraphrase), S8t − S7t: -7.1 [-21.4, +0.0] (0↑ 1↓)
- S7t, the fallback default if the alias graph fails rule 2, is below S1 in Aster 7 v2.1 (original): -5.9 [-13.5, +1.1] (5↑ 14↓)

## Gate records

- BeIR/arguana: 8,674 documents, 500 questions; parse failures none; documents excluded: none; questions excluded: evidence missing 5.
- Aster 7 v2.1: 51 documents, 56 questions; parse failures none; documents excluded: none; questions excluded: unanswerable 3.
- Aster 7 v2.1: 51 documents, 56 questions; parse failures none; documents excluded: none; questions excluded: unanswerable 3.
- EnterpriseRAG-Bench 10M: 7,322 documents, 399 questions; parse failures none; documents excluded: none; questions excluded: evidence ambiguous 1.
- EnterpriseRAG-Bench 10M: 7,322 documents, 28 questions; parse failures none; documents excluded: none; questions excluded: evidence ambiguous 1.
- EnterpriseRAG-Bench 20M: 14,867 documents, 30 questions; parse failures none; documents excluded: none; questions excluded: none.
- EnterpriseRAG-Bench 20M: 14,867 documents, 399 questions; parse failures none; documents excluded: none; questions excluded: evidence ambiguous 1.
- EnterpriseRAG-Bench 20M: 14,867 documents, 28 questions; parse failures none; documents excluded: none; questions excluded: evidence ambiguous 1.
- LegalBench-RAG: 707 documents, 500 questions; parse failures none; documents excluded: none; questions excluded: none.
- LegalBench-RAG: 707 documents, 7 questions; parse failures none; documents excluded: none; questions excluded: none.
- BeIR/nq: 193,714 documents, 500 questions; parse failures none; documents excluded: none; questions excluded: none.
- BeIR/scifact: 5,183 documents, 300 questions; parse failures none; documents excluded: none; questions excluded: none.
- BeIR/scifact: 5,183 documents, 12 questions; parse failures none; documents excluded: none; questions excluded: none.
