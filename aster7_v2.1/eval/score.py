"""Score a retrieval run against eval/questions.jsonl.

Run file (JSONL), one line per question, results in rank order:
  {"qid": "Q01", "results": [{"file": "PRD_Aster7_Family_v1.2.docx", "text": "..."}, ...]}
"file" is the source file name (a path is fine; only the base name is compared).

Usage: python3 eval/score.py eval/questions.jsonl run.jsonl [--budget 8000]

Metrics (answerable questions only, results cut at the token budget, ~4 chars per token):
  evidence_recall   share of gold evidence items returned (a unit from an allowed file containing the anchor
                    as whole words, ignoring case, spacing and the separators | , ; tab)
  current_recall    share of items whose status starts with "current" (the latest truth) returned
  conflict_coverage on *_conflict questions: share of distinct values returned (did we surface every side?)
  all_values        on *_conflict questions: share of questions where every distinct value was returned
  contamination     share of questions that returned any must_not file
Not-answerable questions are listed with how many units were returned; judge them by score threshold.
"""
import argparse, json, os, re
from collections import defaultdict


def norm(s):
    s = s.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"[|,;\t]", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def has(anchor, text):
    """Whole-word match of a normalised anchor inside normalised text."""
    return re.search(r"(?<![a-z0-9])" + re.escape(norm(anchor)) + r"(?![a-z0-9])", text) is not None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("questions"); ap.add_argument("run"); ap.add_argument("--budget", type=int, default=8000)
    a = ap.parse_args()
    Q = {q["qid"]: q for q in map(json.loads, open(a.questions))}
    R = {r["qid"]: r["results"] for r in map(json.loads, open(a.run))}
    per_cat = defaultdict(lambda: defaultdict(list))
    rows = []
    for qid, q in Q.items():
        got, used = [], 0
        for u in R.get(qid, []):
            used += len(u["text"]) / 4
            if used > a.budget and got:
                break
            got.append((os.path.basename(u["file"]), norm(u["text"])))
        if not q["answerable"]:
            rows.append((qid, "negative", f"returned {len(got)} units (should be none or low-confidence)"))
            continue
        hit = [any(f in e["files"] and has(e["anchor"], t) for f, t in got) for e in q["evidence"]]
        m = {"evidence_recall": sum(hit) / len(hit)}
        cur = [h for h, e in zip(hit, q["evidence"]) if e["status"].startswith("current")]
        if cur:
            m["current_recall"] = sum(cur) / len(cur)
        if q["category"].endswith("_conflict"):
            vals = {e["canon"] for e in q["evidence"] if e.get("canon")}
            seen = {e["canon"] for h, e in zip(hit, q["evidence"]) if h and e.get("canon")}
            m["conflict_coverage"] = len(seen) / len(vals)
            m["all_values"] = float(seen == vals)
        m["contamination"] = float(any(f in q["must_not"] for f, _ in got))
        for k, v in m.items():
            per_cat[q["category"]][k].append(v); per_cat["ALL"][k].append(v)
        missed = [e["files"][0] + " :: " + e["anchor"] for h, e in zip(hit, q["evidence"]) if not h]
        rows.append((qid, q["category"], f"recall {m['evidence_recall']:.2f}" + (f"; missed: {missed}" if missed else "")))
    keys = ["evidence_recall", "current_recall", "conflict_coverage", "all_values", "contamination"]
    print(f"budget {a.budget} tokens\n{'category':<16}" + "".join(f"{k:>19}" for k in keys) + f"{'n':>5}")
    for cat in sorted(per_cat, key=lambda c: (c == "ALL", c)):
        d = per_cat[cat]
        print(f"{cat:<16}" + "".join(f"{(sum(d[k]) / len(d[k]) if d[k] else float('nan')):>19.3f}" for k in keys)
              + f"{len(d['evidence_recall']):>5}")
    print()
    for r in rows:
        print(*r, sep="  ")


if __name__ == "__main__":
    main()
