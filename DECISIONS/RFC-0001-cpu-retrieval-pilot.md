---
id: RFC-0001
title: CPU-only context retrieval pilot
status: approved
classification: internal
signoffs_required: 1
approvers: [Hemanth]
requested_by: Hemanth
request_source: Chat request accompanying the research plan PDF
owner: Hemanth
supersedes: []
related_rfcs: []
author: karuturihemanth@gmail.com
created: 2026-12-17
approved_by: [karuturihemanth@gmail.com]
---

# RFC-0001 — CPU-only context retrieval pilot

## 1. Summary
Run a CPU-only pilot of the research plan on public enterprise data samples. Deliver measured retrieval quality, latency and cost estimates, with a recommendation for each stage the laptop can test.

## 2. The need
**User scenario:** Hemanth wants to know which low-cost methods are worth taking into a larger context retrieval benchmark.

**Done means:** The repository contains a repeatable benchmark and a report with measured results, source and model revisions, failure examples, and a record of which gates the pilot could verify.

## 3. Interview record

| # | Question | Answer | Effect |
| --- | --- | --- | --- |
| 1 | Initialize a repo here or use a workspace? | Initialize this directory as a Git repo. | Confirmed |
| 2 | Run a local pilot or the full protocol? | Run the public sample pilot. The laptop has no GPU. | Confirmed |
| 3 | Who requests, owns, and approves the pilot? | Hemanth. | Confirmed |
| 4 | How should the pilot run? | A local Python CLI using uv. | Confirmed |
| 5 | Which rules should the repo record? | Use the PDF's rules. | Confirmed |

### Read-back

- **Confirmed:** Hemanth requested a repeatable local benchmark in the standalone repository and chose the CPU-only sample run under the PDF's rules.
- **Tensions:** The PDF requires a large teacher, human adjudication, and reference hardware. The laptop pilot will report which gates need those resources.
- **Open decisions:** None that block reviewing this proposal.
- **Docs to update after approval:** Update `ARCHITECTURE.md`, `AGENTS.md`, and `CODEMAP.md` when the CLI and run commands exist.

## 4. Proposal
Compare lexical, dense, and hybrid retrieval on pinned public corpus samples with published evidence labels. Use a fixed development split to choose variants and a held-out split to report their performance. Test feasible parsing, routing, hierarchy, reranking, packing, and synthetic access-control variants against the baseline. Record a measured result or the specific blocker for every stage and ablation in the research plan. Preserve source IDs, spans, and version hashes for returned evidence. Report document-level relevance where the published labels identify documents.

Use EnterpriseRAG-Bench as the primary candidate and preserve the published evidence for sampled questions when constructing corpus tiers. Check the published OrgForge sample for usable files and labels. Record the license and intended use of each exact release before using it. The proposal leaves out HERB because its release is marked noncommercial. [EnterpriseRAG-Bench](https://huggingface.co/datasets/onyx-dot-app/EnterpriseRAG-Bench) · [OrgForge](https://github.com/tenurehq/orgforge) · [HERB](https://huggingface.co/datasets/Salesforce/HERB)

## 5. Alternatives considered
- The full protocol requires hardware and human labeling beyond the selected local pilot.
- Hosted inference would expand the available model sizes and conflict with the rules selected from the PDF.

## 6. Risks and objections
- Smaller corpora and laptop timing limit the conclusions. Report actual corpus size, measured hardware and timing, and sampling rules.
- Unavailable teacher or gold judgments make the corresponding gates inconclusive. Report those omissions and identify any proxy metrics.
- Some public sample releases may lack usable labels or suitable terms. Record the reason before omitting a dataset or substituting another listed source.

## 7. Impact
**Repos touched:** `memondemand`. The research pilot is independent. The repository has no existing feature to extend, amend, or depend on.

**Constitution check:** Use CPU inference, verify model terms, keep development and test questions separate, and verify every returned citation against the pinned source.

**Cost / performance / security notes:** Report observed CPU time and latency. Disclose the fixed rate used for cost estimates. Load run inputs from pinned public sources and run inference locally without credentials.

## 8. Cross-repo contract (only if classification is `api`)
N/A, internal.

## 9. Out of scope
Production deployment, hosted inference, new human annotation, the full-size teacher hierarchy, and a full-corpus claim. The pilot will identify which stages require those resources.

## 10. Open questions
_None._
