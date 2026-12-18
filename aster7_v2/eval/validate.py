"""Check the package. Usage: python3 eval/validate.py corpus eval/questions.jsonl

1. Every gold anchor appears inside one text unit of an allowed file (same matching as score.py).
2. Every must_not file exists.
3. Leak scan: terms that would answer a not-answerable question must not appear anywhere.
4. Where-is report: which files mention key conflict values (review by eye after any generator change).
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract import units
from score import norm, has

corpus, qfile = sys.argv[1], sys.argv[2]
U = {f: [norm(u) for u in units(os.path.join(corpus, f))] for f in sorted(os.listdir(corpus))}
bad = 0
for line in open(qfile):
    q = json.loads(line)
    for f in q["must_not"]:
        if f not in U: print(q["qid"], "MISSING must_not file", f); bad += 1
    for e in q["evidence"]:
        for f in e["files"]:
            if f not in U: print(q["qid"], "MISSING file", f); bad += 1; continue
            hits = sum(has(e["anchor"], u) for u in U[f])
            if not hits: print(q["qid"], "ANCHOR NOT FOUND:", f, "|", e["anchor"]); bad += 1
            elif hits > 3 and f == e["files"][0]: print(q["qid"], f"note: anchor in {hits} units of {f}: {e['anchor']!r}")

LEAKS = ["satellite", "india", "rupee", "refresh rate"]
for term in LEAKS:
    where = [f for f, us in U.items() if any(has(term, u) for u in us)]
    if where: print("LEAK?", term, "->", where); bad += 1

print("\nwhere key values appear:")
for v in ["6.8-inch", "6.7", "16 gb", "16gb", "$1,199", "$1,149", "$699", "january 26", "february 5", "slate", "28 countries", "24 countries"]:
    print(f"  {v!r:16}", sorted(f for f, us in U.items() if any(has(v, u) for u in us)))
print("\nfiles:", len(U), "units:", sum(map(len, U.values())), "problems:", bad)
sys.exit(1 if bad else 0)
