---
id: 007-deferred-blind-domains
spec: spec.md
spec_version: 4ca7e251c7ae95a0bcc55421113542b6f1a2b2be99843977531b1c0dda20f1f6
status: not-run
created: 2026-12-20
---

# Evaluations: Deferred blind-question domains

| ID | Scenario | Input | Expected | Covers | How checked |
| --- | --- | --- | --- | --- | --- |
| E1 | Frozen blind files | the four blind files and `config/frozen.json` | hashes match, or the run refuses | AC-1, FR-1 | pytest |
| E2 | Labelling and scoring | one labelled blind domain | no system names in candidates; isolation records pass; S7 against BM25 reported, SEC with its G1 record | AC-2, FR-2, FR-3, FR-4 | run record |
