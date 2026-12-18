"""Tiny BM25 baseline over the reference units, to check the harness end to end.

Usage: python3 eval/bm25_smoke_test.py corpus eval/questions.jsonl question|question_paraphrase > run.jsonl
"""

import json
import math
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract import units

corpus, qfile, field = sys.argv[1], sys.argv[2], sys.argv[3]
tok = lambda s: re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", s.lower())
docs = [(f, u) for f in sorted(os.listdir(corpus)) for u in units(os.path.join(corpus, f))]
toks = [tok(f.replace("_", " ") + " " + u) for f, u in docs]
N, avg = len(toks), sum(map(len, toks)) / len(toks)
df = Counter(t for ts in toks for t in set(ts))
tf = [Counter(ts) for ts in toks]


def score(q, i, k1=1.2, b=0.75):
    L = len(toks[i])
    return sum(
        math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
        * tf[i][t]
        * (k1 + 1)
        / (tf[i][t] + k1 * (1 - b + b * L / avg))
        for t in tok(q)
        if t in tf[i]
    )


for line in open(qfile):
    q = json.loads(line)
    ranked = sorted(range(N), key=lambda i: -score(q[field], i))[:50]
    print(
        json.dumps(
            {
                "qid": q["qid"],
                "results": [
                    {"file": docs[i][0], "text": docs[i][1]}
                    for i in ranked
                    if score(q[field], i) > 0
                ],
            }
        )
    )
