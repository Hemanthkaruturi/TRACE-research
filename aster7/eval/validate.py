"""Check every gold anchor appears in its file. Usage: python3 eval/validate.py corpus eval/questions.jsonl"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract import norm, units

corpus, qfile = sys.argv[1], sys.argv[2]
U = {f: units(os.path.join(corpus, f)) for f in sorted(os.listdir(corpus))}
bad = 0
for line in open(qfile):
    q = json.loads(line)
    for f in q["must_not"]:
        if f not in U:
            print(q["qid"], "MISSING must_not file", f)
            bad += 1
    for e in q["evidence"]:
        for f in e["files"]:
            if f not in U:
                print(q["qid"], "MISSING file", f)
                bad += 1
                continue
            hits = [u for u in U[f] if norm(e["anchor"]) in norm(u)]
            if not hits:
                print(q["qid"], "ANCHOR NOT IN ONE UNIT:", f, "|", e["anchor"])
                bad += 1
            elif len(hits) > 1 and f == e["files"][0]:
                print(q["qid"], f"note: anchor in {len(hits)} units of {f}: {e['anchor']!r}")
print("files:", len(U), "units:", sum(map(len, U.values())), "problems:", bad)
sys.exit(1 if bad else 0)
