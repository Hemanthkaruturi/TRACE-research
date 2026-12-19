import collections, glob, json
from pathlib import Path
from confirmation_track import _settled
from connectors.results.overnight_report import overnight_report

T013 = {"EnterpriseRAG-Bench 10M": "erb10m", "EnterpriseRAG-Bench 20M": "erb20m", "BeIR/arguana": "arguana",
        "BeIR/nq": "nq", "Aster 7 v2.1": "aster", "LegalBench-RAG": "legal", "BeIR/scifact": "scifact"}
runs = []
for f in sorted(glob.glob("runs/c3-scores/runs/score-*/results.json")):
    run = json.loads(Path(f).read_text())
    first = json.loads(Path(f"runs/t013-{T013[run['domain']]}/ingestion.json").read_text())
    runs.append(run | {"index_costs": first["index_costs"], "index_device": first["device"]})
commits = collections.Counter(r["git_commit"][:7] for r in runs)
frozen = all(r.get("frozen") for r in runs)
grading = glob.glob("runs/cross-domain/grading/**/sessions/*.json", recursive=True) + glob.glob(
    "runs/cross-domain/grading/alias-rate*/**/*.json", recursive=True)
clean = sum(1 for g in grading if (d := json.loads(Path(g).read_text()))["tools"] == [] and d["mcp_servers"] == [] and d["model"] == "claude-opus-5-5")
usd = sum(e.get("total_cost_usd") or 0 for g in grading for e in json.loads(Path(g).read_text()).get("events", []) if e.get("type") == "result")
decisions = [l for l in Path("runs/cross-domain/DECISIONS.md").read_text().splitlines() if l.startswith("- ")]
notes = {
    "cost": [
        "- Indexing: the T013 GPU runs (L4, $0.736/h as recorded in runs/gpu-cost-f262156). Tonight's pools reused those vectors and embedded only the units the fix round changed.",
        "- Tonight's GCP: the L4 (about 2.3 h) and the c3-highcpu-22 (about 1.7 h), roughly $4. The estimated total GCP spend for the stage is about $17, under the $25 limit. Both VMs were deleted at 04:38 IST.",
        f"- Opus grading through Claude Code: {len(grading)} sessions, ${usd:.2f} at API-equivalent rates, charged to the Claude plan, not billed.",
        "- OpenRouter (open-weight paraphrases): $0.02.",
        "- Latency is measured on the c3 (reference host); p95 for queries up to 64 tokens is in report.md §4.",
    ],
    "integrity": [
        f"- Every scored run carries frozen=True: {frozen}. Code commits: {dict(commits)}. The freeze check passed on both hosts before every run.",
        f"- Grading isolation: {clean} of {len(grading)} Opus sessions recorded an empty tool list, no MCP servers and model claude-opus-5-5. A session showing anything else is refused by code.",
        "- Blind questions were frozen with hashes before any pool existed. Pools were built by code, and no ranking was written or read. ERB 20M's labels were frozen with a hash before scoring.",
        "- c3 results came back as an archive with sha256 9072b7bf… and GPU records with cfa2b785…, both matched on each end.",
        "- Pre-fix Wikinews pools that reached the shared path were set aside unread (runs/discarded/). See section 7.",
    ],
    "missing": [
        "- English Wikinews and SEC EDGAR 10-K filings: not scored. They have only blind questions, and labelling was stopped to stay within the Claude plan's usage (Wikinews 3 of 40 labelled; SEC not labelled). Their pools are built, hashed and kept, and labelling can resume.",
        "- LegalBench-RAG blind questions: 14 of 30 labelled, not frozen or scored. LegalBench is scored on its original and paraphrase questions.",
        "- SciFact blind questions: not labelled (the brief's cut order). SciFact is scored on its original and paraphrase questions.",
        "- ArguAna and NQ have no paraphrase set. ERB 10M and ERB 20M use the T013 paraphrases.",
        "- Unanswerable in pool: ERB 20M blind, 0 of 30.",
        "- Not done: the H1 checks (the packet is in H1/). Every Opus judgement here is provisional until they pass.",
    ],
    "decisions": decisions,
}
overnight_report(runs, _settled(), 0.736, notes, Path("runs/cross-domain"))
print(len(runs), "runs")
