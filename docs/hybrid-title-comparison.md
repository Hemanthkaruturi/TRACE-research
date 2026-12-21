# Where did titles change hybrid recall?

In the seven original question sets, **S7t averaged 3.60 percentage points above
S7**, weighting collections equally. The largest difference was on LegalBench-RAG
(+26.78 points). On Aster 7, the direction reversed: −8.95 points on the original
questions and −8.71 on paraphrases.

These comparisons pair the two hybrids directly. S7 indexes passage text and
S7t adds title context; neither uses alias expansion. They answer a different
question from the [decision rule](../DECISIONS/RFC-0007-efficiency-round.md),
which checked the effect of titles on S1 and S8. **S7 remains the default.**

## Evidence recall at 8,000 tokens

Each row compares the same question IDs. Higher, lower and tied count questions by
the direction of the change. The last column averages the **size** of the changes,
including zeros. Questions with several evidence items can have fractional recall.

| Collection | Wording | Questions | Higher with titles | Lower | Tied | S7t − S7 (points) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| ArguAna | Original | 500 | 11 | 0 | 489 | +2.20 |
| Aster 7 v2.1 | Original | 56 | 3 | 14 | 39 | −8.95 |
| EnterpriseRAG-Bench 10M | Original | 399 | 8 | 10 | 381 | +0.65 |
| EnterpriseRAG-Bench 20M | Original | 399 | 10 | 11 | 378 | +0.53 |
| LegalBench-RAG | Original | 500 | 160 | 5 | 335 | +26.78 |
| NQ | Original | 500 | 32 | 2 | 466 | +4.43 |
| SciFact | Original | 300 | 1 | 4 | 295 | −0.47 |
| Aster 7 v2.1 | Paraphrase | 56 | 5 | 15 | 36 | −8.71 |
| EnterpriseRAG-Bench 10M | Paraphrase | 28 | 1 | 2 | 25 | −3.57 |
| EnterpriseRAG-Bench 20M | Paraphrase | 28 | 2 | 2 | 24 | +3.06 |

To see how much the average depends on one collection, leave out LegalBench-RAG:
the other six original sets average **−0.27 points**. This is a sensitivity check
chosen after seeing the results, not a reason to exclude that collection.
The pairing measures what changed, not why. It does not isolate which ranker
benefited, or show how a new collection would behave.

## Reproduce from the archived scores

Run this Python snippet from the repository root at `research-v1` or with the same
run files. It reads no models or datasets. As in the [efficiency report](../runs/efficiency/REPORT.md),
the two unverified paraphrase rows and the unverified blind row are excluded.
The underlying evaluation was AI-graded with a same-family cross-check, not
human-verified.

The [report merger](../connectors/results/efficiency_report.py) carries forward
earlier S7t scores and adds the new S7 scores. The check below verifies that the
new S7t recall agrees question by question with the carried-forward recall before
using the two systems from the same run.

```python
import json
from pathlib import Path
from statistics import mean


def scores(folder, name, system):
    path = Path("runs") / folder / "runs" / f"score-{name}" / "results.json"
    cells = json.loads(path.read_text())["cells"]
    (cell,) = [c for c in cells if c["system"] == system and c["budget"] == 8000]
    return {q: s["recall"] for q, s in cell["per_question"].items()}


originals = {}
for wording, tags in [
    ("original", "arguana aster erb10m erb20m legal nq scifact"),
    ("paraphrase", "aster erb10m erb20m"),
]:
    for tag in tags.split():
        name = f"{tag}-{wording}"
        folder = "efficiency/c3" if tag.startswith("erb") else "efficiency/round2"
        plain = scores(folder, name, "S7")
        titled = scores(folder, name, "S7t")
        assert titled == scores("c3-scores", name, "S7t")
        assert plain.keys() == titled.keys()
        gaps = [100 * (titled[q] - plain[q]) for q in plain]
        print(
            name,
            len(gaps),
            sum(d > 0 for d in gaps),
            sum(d < 0 for d in gaps),
            gaps.count(0),
            f"{mean(gaps):+.2f}",
        )
        if wording == "original":
            originals[tag] = mean(gaps)

print("All original sets:", round(mean(originals.values()), 2))
print("Without LegalBench-RAG:", round(mean(v for k, v in originals.items() if k != "legal"), 2))
```

This is an exploratory comparison of previously scored questions, not a fresh
confirmation. A new test would need unseen questions and a decision threshold
fixed before scoring, as proposed in [future work](../runs/efficiency/future-work.md).
