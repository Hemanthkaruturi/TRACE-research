---
id: 002-retrieval-benchmark-scale
spec: spec.md
spec_version: 1ae36c43eb89b62c95fccf621760c941c5a24d092f635554117afdb9602d42aa
status: not-run
created: 2026-12-17
---

# Evaluations: Context retrieval benchmark at scale

| ID | Scenario | Input | Expected | Covers | How checked |
| --- | --- | --- | --- | --- | --- |
| E1 | Laptop command | Pilot split, fresh output path, pinned public data | Separate laptop artifacts show reference stages as pending | AC-1 | Spec §8 steps 1–2 |
| E2 | Cohort accounting | Original 100 IDs and the pinned 500-question release | 94 labeled exposed, 376 labeled clean holdout, 30 without document labels. Duplicate and unknown IDs fail | AC-2 | `tests/test_scale.py` and cohort manifest |
| E3 | Matched tier fixture | One gold source, three decoys, and two corpus token budgets | Gold is present in both nested tiers, and per-query results align by ID | AC-3 | `tests/test_scale.py` |
| E4 | Additive routing, provenance and access | One public and one restricted source, with a routing card for each | Original units remain indexed, promoted evidence resolves, and the restricted source is never returned to the public persona | AC-4, guardrail: cited provenance | `tests/test_scale.py` |
| E5 | CPU reranker pairing | Frozen 50-unit lists; original settings and a new padding or batch configuration | Exact input order can be reconstructed. The report shows nDCG, per-stage timings, and the 60 ms gate | AC-5, guardrail: local licensed inference | Spec §8 steps 1–2 and `tests/test_scale.py` |
| E6 | Diagnostic annotations | A raw text file, email and PDF, an ISO timestamp, two named aliases, and generated OrgForge questions | Reference spans round-trip, a timestamp date is found, alias decisions are checked, and 300 or more source-labeled questions are generated | AC-6 | Spec §8 step 2 and `tests/test_scale.py` |
| E7 | Teacher packet | A packet with one query and two cited documents | Referenced IDs can be scored, invented IDs are counted and excluded, and cohort ID is retained | AC-7 | `tests/test_scale.py` |
| E8 | Bootstrap repeat | Two matched query score sets and a known seed | Interval repeats exactly. Identical variants produce zero-width difference intervals | AC-8 | `tests/test_scale.py` |
| E9 | Required resources missing | A remote model URL or an unavailable local endpoint | The teacher fails closed with an explicit reason. Laptop results remain usable | AC-1, AC-7, guardrail: local licensed inference | `tests/test_scale.py` |
| E11 | OpenRouter teacher cap and provenance | A mocked OpenRouter response with usage cost, a spent total near US$10, and a missing API key | Cost accumulates from reported usage. The stage stops before a request whose worst-case cost would pass the cap. Provider and model are recorded, a missing key fails with an explicit reason, and the key never appears in run files | AC-7, guardrail: hosted teacher only | `tests/test_scale.py` |
| E12 | BM25 teacher pools | Fixture corpus, three labelled questions, one gold document ranked 30th by BM25 | Each pool has BM25's top documents in BM25 order with one best unit each; BM25's scores are on that order; the missing gold counts as a miss for teacher and BM25 alike; unlabelled questions are left out | AC-7 | `tests/test_scale.py` |
| E10 | Reference execution | Supplied CPU with pinned corpus and supplied GPU with approved teacher | All three reference tiers, routing ablations and the teacher panel are measured. Budgets and held-out IDs match | AC-3, AC-4, AC-7, AC-8 | Spec §8 step 3 |

## Scenario catalogue (things real users will do that nobody wrote down)
- An unlabeled question is distinct from a labeled question whose source ID cannot be mapped.
- A source with no complete text can still be a labeled source. Record parse failure and avoid inventing a span.
- The teacher endpoint can stop after some responses. Preserve received records and identify unresolved panel entries.
