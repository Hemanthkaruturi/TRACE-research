# Efficiency round (spec 006)

**AI-graded with a same-family cross-check; not human-verified.** Rows whose spot check failed are left out of every claim below and listed in section 7 (spec 005 FR-7a).

## 1. Answer under the amended rule

**S7 is the default, with the alias graph as an option.** Title context: dropped.
- title context loses clearly: S1t against S1 in Aster 7 v2.1 (paraphrase)
- the alias graph loses clearly in BeIR/nq
- the alias graph failed G1 in BeIR/arguana, LegalBench-RAG, SEC EDGAR 10-K filings
- S8t average gain over BM25: +13.0 [+11.5, +14.5]
- S7t average gain over BM25: +12.2 [+10.7, +13.7]
- S8 average gain over BM25: +8.3 [+6.9, +9.7]
- S7 average gain over BM25: +8.6 [+7.4, +9.9]
- Wins kept after Holm: BeIR/arguana (original), Aster 7 v2.1 (paraphrase), EnterpriseRAG-Bench 10M (paraphrase), LegalBench-RAG (original), BeIR/nq (original), BeIR/scifact (original), EnterpriseRAG-Bench 10M (original), EnterpriseRAG-Bench 20M (paraphrase), EnterpriseRAG-Bench 20M (original).

## 2. Equivalence checks

| Domain | Expansions identical | Lowest vector cosine | Context sets identical (lowest system) | Verdict |
| --- | --- | --- | --- | --- |
| Aster 7 v2.1 | 112 of 112 | 0.999997 | 100.0% | carried over |
| BeIR/arguana | 500 of 500 | 0.999998 | 100.0% | carried over |
| BeIR/nq | 500 of 500 | 0.999997 | 100.0% | carried over |
| BeIR/scifact | 332 of 332 | 0.999999 | 100.0% | carried over |
| EnterpriseRAG-Bench 10M | 427 of 427 | 0.999998 | 100.0% | carried over |
| EnterpriseRAG-Bench 20M | 487 of 487 | 0.999997 | 100.0% | carried over |
| LegalBench-RAG | 537 of 537 | 0.999996 | 99.8% | carried over |

## 3. Indexing cost per 1M tokens (L4)

Limit $0.05.

| Domain | RFC-0006 | This round |
| --- | ---: | ---: |
| EnterpriseRAG-Bench 10M | $0.0247 | $0.0232 |
| BeIR/nq | $0.0531 | $0.0357 |

## 4. Latency on the c3, p95 ms for queries up to 64 tokens

Limit 300 ms. RFC-0006 → this round.

| Domain | Wording | S1 | S7 | S7t | S8 | S8t |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BeIR/arguana | original | 1 → 1 | 173 | 182 → 186 | 206 → 165 | 175 → 183 |
| Aster 7 v2.1 | original | 0 → 0 | 138 | 144 → 141 | 151 → 144 | 141 → 143 |
| Aster 7 v2.1 | paraphrase | 0 → 0 | 136 | 143 → 143 | 139 → 143 | 145 → 145 |
| EnterpriseRAG-Bench 10M | original | 2 → 2 | 172 | 175 → 175 | 174 → 174 | 176 → 179 |
| EnterpriseRAG-Bench 10M | paraphrase | 2 → 2 | 166 | 159 → 177 | 172 → 174 | 177 → 175 |
| EnterpriseRAG-Bench 20M | original | 3 → 3 | 175 | 177 → 175 | 182 → 179 | 179 → 177 |
| EnterpriseRAG-Bench 20M | paraphrase | 4 → 4 | 175 | 171 → 170 | 169 → 177 | 165 → 176 |
| LegalBench-RAG | original | 3 → 3 | 169 | 167 → 164 | 206 → 177 | 203 → 177 |
| BeIR/nq | original | 4 → 4 | 146 | 145 → 145 | 391 → 153 | 391 → 154 |
| BeIR/scifact | original | 1 → 1 | 154 | 158 → 155 | 159 → 157 | 158 → 153 |

## 5. S7 against BM25 (S1)

Evidence recall at 8K, S7 − S1, 95% interval, questions improved ↑ and worsened ↓. These question sets were scored before and their results seen (RFC-0007 §4).

- BeIR/arguana (original): +15.8 [+12.6, +19.0] (80↑ 1↓)
- Aster 7 v2.1 (original): +3.0 [-2.3, +7.7] (8↑ 1↓)
- Aster 7 v2.1 (paraphrase): +12.0 [+5.4, +19.3] (13↑ 1↓)
- EnterpriseRAG-Bench 10M (original): +3.8 [+1.7, +6.1] (21↑ 11↓)
- EnterpriseRAG-Bench 10M (paraphrase): +26.3 [+10.7, +42.9] (8↑ 1↓)
- EnterpriseRAG-Bench 20M (original): +2.8 [+0.8, +4.9] (18↑ 12↓)
- EnterpriseRAG-Bench 20M (paraphrase): +19.6 [+7.1, +33.9] (6↑ 0↓)
- LegalBench-RAG (original): +11.8 [+8.8, +14.7] (78↑ 10↓)
- BeIR/nq (original): +14.2 [+11.2, +17.3] (82↑ 1↓)
- BeIR/scifact (original): +9.0 [+5.8, +12.5] (35↑ 2↓)

## 6. Re-scored domains

- none

## 7. Unverified rows; pending human rating

These rows' spot checks failed (spec 005 FR-7a). They are not re-rated by a model and are left out of the decision, the averages, the latency and S7 tables, and every other claim in this report.

| Domain | Wording | Spot check | C1 agreement | Rule |
| --- | --- | --- | --- | --- |
| BeIR/scifact | paraphrase | paraphrase review | 11 of 15 | 14 of 15 |
| LegalBench-RAG | paraphrase | paraphrase review | 7 of 15 | 14 of 15 |
| EnterpriseRAG-Bench 20M | blind | evidence labels | 14 of 20 | 18 of 20 |

- In both paraphrase sheets, every disagreement is C1 accepting a paraphrase that Opus rejected. C1 did not have spec 003's paraphrase criteria.
- In the label sheet, all 6 disagreements are candidates Opus labelled partly relevant and C1 counted as evidence. The pre-registered rule is unchanged: only relevant units are evidence.
- The 8 alias sheets passed (14 or 15 of 15; Aster 12 of 12, its whole sheet). They stand.

## 8. Future work

- **Title context for the hybrid, pre-registered.** Titles were dropped because BM25 loses with them (S1t − S1, Aster paraphrase). The hybrid's own title test, S7t against S7, has only been seen on question sets already scored. Pre-register it on fresh pilot questions, with its threshold fixed before any result.
- **The alias graph as an unvalidated option for codename-heavy collections.** It loses clearly in NQ and failed G1 in ArguAna, LegalBench-RAG and SEC. It stays available as an option, but it has not passed validation anywhere, and it should not be offered as validated until a pre-registered test on a codename-heavy collection passes.
- **The wrong-product issue.** On Aster 7 v2.1, S7 puts a wrong-product (`must_not`) file in the 8K context on 19.6% of answerable questions in both wordings, the same as BM25 (19.6% original, 21.4% paraphrase). No measured system clearly reduces it (S7t and S8t are lowest, at 16.1% on the original wording). The default does not fix it, and it needs its own design.
- **Deferred domains.** Labelling and scoring the Wikinews, SEC, LegalBench-RAG and SciFact blind questions is in `specs/007-deferred-blind-domains` (deferred, not done).
