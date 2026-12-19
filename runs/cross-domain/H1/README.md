# H1 spot-checks for the overnight run

Opus 5.5 rated every alias, reviewed the paraphrases and labelled the pools. These sheets hold a seeded sample of each, blank, with no Opus answer shown. Until they are checked, every result in REPORT.md is **provisional**.

| Sheets | What to fill | Opus stands if H1 agrees on |
| --- | --- | --- |
| aliases-<domain>.csv (15 rows each) | answer: yes or no, using the guide at the top of the sheet | 14 of 15 |
| paraphrases-<domain>.csv (15 rows each, SciFact and LegalBench-RAG) | decision: accept or reject | 14 of 15 |
| labels-enterpriserag-bench-20m.csv (20 rows) | label: relevant / partly relevant / not relevant | 18 of 20 |

If H1 agrees less, H1 rates the whole sheet and H1's ratings replace Opus's for that domain.

## Recompute

The copies here are for reading. Fill in each sheet at its original path: the `--H1.csv` beside runs/g1-alias-sheets-3/<domain>.csv, the one beside runs/cross-domain/grading/paraphrase-review/<domain>/review.csv, and the labels sheet here. Then run:

```
uv run python app.py --benchmark confirmation --phase g1 --output runs/cross-domain
PYTHONPATH=. uv run python runs/cross-domain/make_report.py
```

The first command rewrites G1.md, settling each domain by Opus or H1. The second rebuilds REPORT.md and report.md from the scored runs in runs/c3-scores. If the label or paraphrase check fails for a domain, its blind or paraphrase rows must be re-scored before they can stand.
