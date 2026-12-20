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
