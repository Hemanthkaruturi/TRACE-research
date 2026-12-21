# Aster 7: do the same questions retrieve a flagged file after paraphrasing?

**Yes for 10 of the 11 flagged originals.** At 8,000 tokens, S7 returns at least one
file on the question's `must_not` list for 11 of 56 questions in each wording.
The [published 19.6% rates](../runs/efficiency/REPORT.md#8-future-work) are equal,
but one question loses the flag and a different one gains it.

| S7 budget | Both wordings flagged | Original only | Paraphrase only | Neither |
| ---: | ---: | ---: | ---: | ---: |
| 2,000 | 8 | 0 | 0 | 48 |
| 8,000 | 10 | 1 | 1 | 44 |

The [Aster 7 v2.1 questions](../aster7_v2.1/eval/questions.jsonl) explain why the
denominator matters. Of 56 answerable questions, **19 have a nonempty exclusion
list**. The other 37 cannot trigger this metric. Among those 19, 11 (57.9%) are
flagged in each wording at 8K and 12 are flagged in at least one wording.
This is a diagnostic subset, not a replacement for the benchmark denominator.

A flag can coexist with complete evidence recall. At 8K, **6 of the 11** flagged
originals and **3 of the 11** flagged paraphrases also retrieve every labelled
evidence item. A filter could remove a flag while losing evidence. For a future
comparison, look at both outcomes on the same questions.

## Reproduce from the archived scores

From the repository root at `research-v1`, or a checkout with the same run files,
run the following with Python 3.12. It reads only the generated question labels
and the two [efficiency round 2](../runs/efficiency/round2/runs/) S7 score files.
It does not rerun retrieval.

```python
import json
from pathlib import Path

questions = Path("aster7_v2.1/eval/questions.jsonl").read_text().splitlines()
labels = {q["qid"]: q for q in map(json.loads, questions) if q["answerable"]}
eligible = {qid for qid, q in labels.items() if q["must_not"]}
print("answerable, eligible:", len(labels), len(eligible))

root = Path("runs/efficiency/round2/runs")
for budget in (2000, 8000):
    pairs = []
    for wording in ("original", "paraphrase"):
        path = root / f"score-aster-{wording}" / "results.json"
        cells = json.loads(path.read_text())["cells"]
        (cell,) = [c for c in cells if c["system"] == "S7" and c["budget"] == budget]
        scores = cell["per_question"]
        assert scores.keys() == labels.keys()
        flagged = {q for q, s in scores.items() if s["contamination"]}
        assert flagged <= eligible
        pairs.append(flagged)
        print(
            budget,
            wording,
            "flagged, also full:",
            len(flagged),
            sum(scores[q]["recall"] == 1 for q in flagged),
        )
    a, b = pairs
    print(
        budget,
        "both, original only, paraphrase only, neither:",
        len(a & b),
        len(a - b),
        len(b - a),
        len(labels.keys() - (a | b)),
    )
```

[Scoring](../core/retrieval/product_brief.py) checks file membership, not whether
a wrong answer was given. Matching flags do not establish that the same file was
returned. An empty list does not certify that all returned files were appropriate.
These are descriptive counts on previously scored questions, not a new holdout.
