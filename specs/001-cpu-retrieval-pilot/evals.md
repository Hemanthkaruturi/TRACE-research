---
id: 001-cpu-retrieval-pilot
spec: spec.md
spec_version: 9ce9f69ec967180c3bd12b02f9bb33030f5584427b60b0efe21c54789cd3fd25
status: passed
created: 2026-12-17
---

# Evaluations: CPU-only context retrieval pilot

| ID | Scenario | Input | Expected | Covers | How checked |
| --- | --- | --- | --- | --- | --- |
| E1 | Public run | Onyx and OrgForge releases | Four documented output artifacts, with both dataset assessments | AC-1, AC-2 | Spec §8 steps 1–2 |
| E2 | Fixed stratified split | 15 questions from three equally sized categories | Three development IDs, 12 test IDs, no overlap, and stable membership under reversed input | AC-3 | `tests/test_scoring.py` |
| E3 | Gold preservation | Two gold IDs, a fixed distractor pool, and a tiny tier | Both gold IDs survive and misses are listed independently | AC-3 | `tests/test_scoring.py` |
| E4 | Relevance denominator and duplicates | Two relevant documents, two hits to the first only, and an unlabeled question | Recall is 0.5, with one scorable question and one unlabeled question | AC-4 | `tests/test_scoring.py` |
| E5 | Stale or incorrect citation | The span for café and a version from earlier text | The original citation resolves and the stale version fails | AC-5, guardrail: cited provenance | `tests/test_scoring.py` |
| E6 | Permissions | An allowed Slack unit and a restricted Gmail unit | Only the Slack unit can be packed for the Slack persona and leak count is zero | AC-5 | `tests/test_scoring.py` |
| E7 | Honest unavailable result | Missing teacher hierarchy and a measured BM25 run | Teacher gate is unavailable and BM25 measurements remain visible | AC-6 | `tests/test_benchmark.py` and spec §8 step 2 |
| E8 | Rate-card units | 16 CPU-seconds, two queries, 16-vCPU hourly rate of USD 0.714 | Pilot serving estimate is USD 0.0991667 per thousand queries | AC-7 | `tests/test_benchmark.py` |
| E9 | Local execution | Pinned encoder and reranker | CPU provider, register includes model card and license revisions | AC-2, guardrail: local licensed inference | Spec §8 steps 1–2 and run metadata |
| E10 | Zero candidates or invalid primary data | Empty ranking, or missing primary questions | Ranking scores zero against existing gold, missing questions raise an explicit error | AC-4, spec §7 | `tests/test_scoring.py` |
| E11 | Large payload and repeatability | Official Onyx artifact and a bounded token tier | Gold IDs and sampled tier are recorded without retaining the full corpus in memory | AC-1, AC-3 | Spec §8 step 1 and corpus manifest |

## Scenario catalogue (things real users will do that nobody wrote down)
- Research data can contain no-answer questions, Unicode offsets, multiple evidence units from one document, and permission groups with few relevant documents.
- Two runs use separate output paths and complete shared cache files atomically.

The fixture tests and the actual laptop run verified the acceptance scenarios. The source audit
reopened the pinned corpora, confirmed the sample and gold IDs, and matched all 126 saved example
citations. See [validation.json](../../runs/pilot/validation.json).
