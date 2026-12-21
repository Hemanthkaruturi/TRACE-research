---
id: RFC-0008
title: Test title context separately for BM25 and dense retrieval
status: draft
classification: internal
signoffs_required: 1
approvers: [Hemanth]
requested_by: molotovsingh
request_source: Contributor discussion of TRACE PR 3 and the efficiency report, section 8
owner: 131940902+molotovsingh@users.noreply.github.com
supersedes: []
related_rfcs: [RFC-0006, RFC-0007]
author: 131940902+molotovsingh@users.noreply.github.com
created: 2026-12-21
---

# RFC-0008 — Test title context separately for BM25 and dense retrieval

## 1. Summary

Should TRACE give the document title to just one half of its hybrid retriever?
Compare the two missing combinations against S7 and S7t, changing nothing else.
This is a proposal for an exploratory comparison, not a change to the default.

## 2. The need

[PR #3](https://github.com/Hemanthkaruturi/TRACE-research/pull/3) compares
published 8K recall on the original questions. Adding titles to both rankers
gained 26.78 percentage points on LegalBench-RAG but lost 8.95 on Aster 7 v2.1.
That comparison cannot tell us whether the change came from lexical matching,
dense retrieval or the interaction between the two. S1t versus S1 measures
BM25 alone, not its effect inside a fused ranking.

**Done means** Hemanth can see what each ranker gains or loses from title
context while the other ranker stays fixed, including where the two disagree.
A result that supports neither new combination is useful.

## 3. Interview record

| # | Question | Answer | Effect |
| --- | --- | --- | --- |
| 1 | Which research direction should come first? | The contributor agreed to start with asymmetric hybrid retrieval, proposing it before implementation. | Confirmed |
| 2 | Should the experiment cover the full eligible set or begin with a pilot? | The contributor chose the full comparison: seven original collections and three eligible paraphrase sets, subject to compatible inputs. | Confirmed |

### Read-back

- **Confirmed:** Draft the comparison of title placement for review. Implementation awaits Hemanth's approval.
- **Tension:** The published collections motivated the hypothesis. They cannot independently confirm it.
- **Scope:** All ten eligible rows. Do not substitute a smaller pilot if inputs are missing.
- **Docs after approval:** A separate experiment spec and freeze, not a revision of the completed experiments.

## 4. Proposal

Use the [ten eligible rows from the efficiency round](../runs/efficiency/REPORT.md#5-s7-against-bm25-s1):

| Collection | Original | Paraphrase |
| --- | --- | --- |
| ArguAna | Yes | No |
| Aster 7 v2.1 | Yes | Yes |
| EnterpriseRAG-Bench 10M | Yes | Yes |
| EnterpriseRAG-Bench 20M | Yes | Yes |
| LegalBench-RAG | Yes | No |
| NQ | Yes | No |
| SciFact | Yes | No |

Compare four rankings for each question. “Plain” retains the usual structure,
including table headers. “Titled” adds the existing readable title to the index
text only. The ranking can change which passages are returned, but not the
text, citation or token charge of an individual passage.

| System | BM25 | Dense | Role |
| --- | --- | --- | --- |
| S7 | Plain | Plain | Current default |
| S7a | Titled | Plain | Proposed lexical-only title |
| S7b | Plain | Titled | Proposed dense-only title |
| S7t | Titled | Titled | Existing comparison |

**Measure the difference on the same questions.** Primary: evidence recall at
8,000 tokens. Secondary: 2,000 tokens. Report paired differences in percentage
points by collection and wording, with improved, worsened and tied counts and
paired 95% bootstrap intervals. Use the same resampled questions across all four
systems within a row. Average the seven original collections equally; show
paraphrases separately. Never treat two wordings as independent replications.

| What changes? | Other ranker plain | Other ranker titled |
| --- | --- | --- |
| BM25 gets titles | S7a − S7 | S7t − S7b |
| Dense gets titles | S7b − S7 | S7t − S7a |

Report the interaction as **(S7t − S7b) − (S7a − S7)**. For example, a title
might help BM25 only if the dense ranker has not already promoted the same
passages. Show both effects even when the average looks favourable.

**Keep the comparison fair.** Use the same question text, evidence units,
eligibility rules, model, token limits, ranking depth, reciprocal rank fusion
and packing as the controls. No aliases or domain-specific switches. Report
the fraction of units with a usable title and how often titles cause the dense
encoder to truncate an otherwise uncut input. Show document concentration and,
on Aster, wrong-product contamination alongside recall.

**Check identity before fusion.** [Fusion](../core/retrieval/scoring.py) combines
hits by position. The [plain and titled views](../connectors/search/domain_runner.py)
must agree in order on source, version, span, evidence and token count. Stop on
a mismatch, even if the lists have equal length. On a corpus with no titles,
the four rankings should agree. Validate the two controls against their native
paths before interpreting either new result.

## 5. Alternatives considered

- **Compare only S7a with S7.** This misses the dense-only effect and cannot
  distinguish an interaction from a simple gain.
- **Infer the mixed rankings from published scores.** Recall summaries do not
  contain the two ordered candidate lists. Even final fused rankings alone
  cannot reconstruct the missing combinations.
- **Tune fusion weights at the same time.** That would obscure the effect of
  title placement. Keep weights fixed.

## 6. Risks and objections

The [efficiency report](../runs/efficiency/REPORT.md) identifies the fresh
hybrid title test as future work. This comparison uses previously seen questions.
Its intervals describe uncertainty within those sets, not a selection rule.
Do not choose a default or claim confirmation from them. Any later confirmation
needs fresh questions and a decision threshold fixed before seeing results.

A title can displace passage text at the encoder limit. The measured effect is
therefore the effect of title placement under the current cap, not a pure
measure of title meaning. A gain in recall can also coincide with more
wrong-product material. Report both, without tuning on those failures.

## 7. Impact

**Repository:** TRACE only. This extends the research in RFC-0006 and RFC-0007
without changing their decisions, historical results or frozen configuration.

**Constitution:** Freeze the public input revisions, eligible questions, labels,
settings, code, seeds and comparisons separately before scoring. Keep the
[three unverified rows](../runs/efficiency/REPORT.md#7-unverified-rows-pending-human-rating)
excluded. Keep inference on local CPUs, CPU indexing supported and model
licences unchanged. Verify every citation against its source span and version;
report any invalid citation or unauthorised result as a failed check.

**Resources:** The two mixed systems need no third representation. Reuse only
verified compatible artefacts: source identity alone is not sufficient for
dense vectors when the index text changes. Establish which inputs are available
before estimating work. If any row cannot be reproduced with compatible inputs,
report the missing inputs to Hemanth and pause before scoring. Do not drop a
row or treat archived recall as a substitute for a ranking.

Report indexing cost, measured query latency by length,
host, weights, environment and pass criteria checked. Shared computation for
scoring is not a standalone latency measurement.

## 8. Cross-repo contract

N/A, internal.

## 9. Out of scope

Changing S7, the pre-existing decision rule or any published score; tuning
rankers; new models or dependencies; deferred blind sets; paid infrastructure
or hosted grading. No benchmark run is authorised by this draft.

## 10. Open questions

No open scope questions. Hemanth's review and approval are pending.
