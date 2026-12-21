# Where does S7 lose labelled evidence?

**S7 retrieved no labelled evidence in 716 of 2,654 original question instances at
2K. Of those, 310 retrieved some evidence at 8K with the same ranking.** For the
remaining 406, a zero score does not tell us whether any matching passage reached
the rankers' candidate lists. That is the next measurement worth making.

## What the public scores tell us

A miss means zero recall under the collection's own scoring rule, not that the
answer was wrong or that no useful evidence exists. The three rightmost columns
partition S7's 8K misses. They are comparisons, not a way to pick a system at
query time.

| Collection | Instances | S7 misses at 2K | Recovered at 8K | S7 misses at 8K | S1 hits | S1 misses, another system hits | All seven miss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ArguAna | 500 | 114 | 94 | 20 | 1 | 12 | 7 |
| Aster 7 v2.1 | 56 | 10 | 9 | 1 | 1 | 0 | 0 |
| EnterpriseRAG-Bench 10M | 399 | 51 | 15 | 36 | 2 | 2 | 32 |
| EnterpriseRAG-Bench 20M | 399 | 62 | 19 | 43 | 3 | 4 | 36 |
| LegalBench-RAG | 500 | 366 | 106 | 260 | 7 | 163 | 90 |
| NQ | 500 | 57 | 34 | 23 | 1 | 16 | 6 |
| SciFact | 300 | 56 | 33 | 23 | 2 | 1 | 20 |
| **Total** | **2,654** | **716** | **310** | **406** | **17** | **198** | **191** |

These are counts by collection and question, not independent trials. Both
EnterpriseRAG tiers contain the same 399 question IDs. All 32 IDs missed by
every system at 10M are also missed at 20M. The totals are not the report's
equal-weight collection average. No paraphrases or blind questions are included.

The 17 cases where BM25 (S1) hits and S7 misses are a useful first check:
S7 also uses plain BM25. Compare its actual lexical candidates with S1 before
attributing the difference to fusion. In the 191 shared misses, the seven
systems are not seven independent checks of the labels. They share upstream
processing. Neither count diagnoses faulty labels or a defective ranker.

## Proposed measurement, not an implementation

The [confirmation report](../connectors/results/confirmation_report.py) already
compares S1 and S8t outcomes. The [product-brief scorer](../core/retrieval/product_brief.py)
already classifies missed anchors. The narrower gap is to locate the last stage
where S7 still had a match, without changing its output.

For each S7 zero-recall question and budget, check the following in order.
Use the same question eligibility rules at every stage, without changing when
the live ranking applies them. Match documents, spans or file-and-anchor pairs
as the [existing scorer](../connectors/search/domain_runner.py) does.

1. **No matchable unit:** no eligible indexed unit matches any labelled item.
   Investigate the corpus, source mapping, segmentation and labels separately.
2. **Candidate miss:** a matchable unit exists, but neither the BM25 nor dense
   top 256 contains one.
3. **Fusion cutoff:** at least one candidate list contains a match, but none
   survives the [fused top 256](../core/retrieval/scoring.py).
4. **Outside the budget:** the eligible fused ranking contains a match, but its
   packed prefix does not. This does not by itself establish a packing defect:
   the relevant result might simply rank too low.

If any required stage is unavailable, record **unknown**, not a miss at that
stage. If packed evidence matches but recorded recall is zero, stop and reconcile
the scoring discrepancy. Do not infer these stages from the archived scores.

A first check on invented examples should cover each outcome and verify that
diagnostics leave rankings, citations, budget usage and scores unchanged. Keep
diagnostics outside timed retrieval. Report counts, not query or passage text.
Any experiment needs separate approval and frozen inputs. No new system was run.

## Reproduce the counts

Run this Python snippet from the repository root at `research-v1`, or against the
same archived files. It reads the [efficiency round](../runs/efficiency/) scores
and checks the all-system misses against the [report merger's](../connectors/results/efficiency_report.py)
choice of S7 from that round and the other six systems from the earlier run.
No collection required re-scoring. The original evaluation was AI-graded with
a same-family cross-check, not human-verified.

```python
import json
from pathlib import Path

systems = {"S1", "S1t", "S7", "S7t", "S8", "S8t", "C1"}


def misses(folder, tag):
    path = Path("runs") / folder / "runs" / f"score-{tag}-original" / "results.json"
    run = json.loads(path.read_text())
    ids = set(run["query_tokens"])
    assert run["frozen"] and run["wording"] == "original" and len(ids) == run["questions"]
    zeros = {}
    for cell in run["cells"]:
        scores = cell["per_question"]
        assert scores.keys() == ids
        zeros[cell["system"], cell["budget"]] = {
            q for q, row in scores.items() if row["recall"] == 0
        }
    return ids, zeros


rows, cohorts, shared = [], {}, {}
for tag in "arguana aster erb10m erb20m legal nq scifact".split():
    folder = "efficiency/c3" if tag.startswith("erb") else "efficiency/round2"
    ids, new = misses(folder, tag)
    previous, old = misses("c3-scores", tag)
    assert ids == previous
    small, large = new["S7", 2000], new["S7", 8000]
    assert large <= small and new["S1", 8000] == old["S1", 8000]
    both = large & old["S1", 8000]
    all_miss = set.intersection(*(new[s, 8000] for s in systems))
    assert all_miss == large.intersection(*(old[s, 8000] for s in systems - {"S7"}))
    cohorts[tag], shared[tag] = ids, all_miss
    row = [
        len(x) for x in (ids, small, small - large, large, large - both, both - all_miss, all_miss)
    ]
    print(tag, row)
    rows.append(row)

print("Totals:", list(map(sum, zip(*rows))))
assert cohorts["erb10m"] == cohorts["erb20m"]
assert shared["erb10m"] <= shared["erb20m"]
```
