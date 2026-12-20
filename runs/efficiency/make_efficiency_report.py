"""Builds runs/efficiency/REPORT.md (spec 006 FR-9) from the RFC-0006 runs, this round's runs
and the equivalence records. Index costs: this round's fresh L4 runs for NQ and ERB 10M, T013
for the rest (spec 006 FR-5)."""

import json
import logging
from pathlib import Path
from typing import Any

from confirmation_track import _settled
from connectors.results.efficiency_report import Scored, efficiency_report

USD_PER_HOUR = 0.736
TAGS = {
    "EnterpriseRAG-Bench 10M": "erb10m",
    "EnterpriseRAG-Bench 20M": "erb20m",
    "BeIR/arguana": "arguana",
    "BeIR/nq": "nq",
    "Aster 7 v2.1": "aster",
    "LegalBench-RAG": "legal",
    "BeIR/scifact": "scifact",
}
NEW = [
    Path("runs/efficiency/round2/runs"),
    Path.home() / "memondemand-artifacts/efficiency-2026-12-20/runs",
]
FRESH = {
    "nq": "runs/efficiency/l4/runs/cost-nq",
    "erb10m": "runs/efficiency/round2/runs/cost-erb10m",
}


def load(path: Path) -> dict[str, Any]:
    record: dict[str, Any] = json.loads(path.read_text())
    return record


def usd(costs: dict[str, Any]) -> float:
    return float(costs["s7t_seconds"] / 3600 * USD_PER_HOUR / costs["s7t_tokens"] * 1e6)


equivalence = {
    (record := load(Path(f)))["domain"]: record
    for f in sorted(Path("runs/efficiency/equivalence").glob("*.json"))
}
scored, costs = [], {}
for f in sorted(Path("runs/c3-scores/runs").glob("score-*/results.json")):
    folder = f.parent.name
    new_path = next(
        p / folder / "results.json" for p in NEW if (p / folder / "results.json").exists()
    )
    old, new = load(f), load(new_path)
    tag = TAGS[old["domain"]]
    t013 = load(Path(f"runs/t013-{tag}/ingestion.json"))["index_costs"]
    index = load(Path(FRESH[tag]) / "ingestion.json")["index_costs"] if tag in FRESH else t013
    if tag in FRESH:
        costs[old["domain"]] = (usd(t013), usd(index))
    rescore = equivalence[old["domain"]]["rescore"]
    scored.append(Scored(old | {"index_costs": index}, new | {"index_costs": index}, rescore))
# Spec 005 FR-7a: rows whose C1 spot check failed are left out of every final claim.
UNVERIFIED = {
    ("BeIR/scifact", "paraphrase"),
    ("LegalBench-RAG", "paraphrase"),
    ("EnterpriseRAG-Bench 20M", "blind"),
}
STANDING = (
    "**AI-graded with a same-family cross-check; not human-verified.** Rows whose spot check "
    "failed are left out of every claim below and listed in section 7 (spec 005 FR-7a)."
)
kept = [s for s in scored if (s.new["domain"], s.new["wording"]) not in UNVERIFIED]
report = efficiency_report(kept, equivalence, costs, _settled(), USD_PER_HOUR, STANDING)
extra = [Path(f"runs/efficiency/{name}.md").read_text() for name in ("unverified", "future-work")]
Path("runs/efficiency/REPORT.md").write_text("\n".join([report, *extra]))
logging.basicConfig(level=logging.INFO)
logging.getLogger(__name__).info("%d runs, %d kept", len(scored), len(kept))
