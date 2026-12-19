"""REPORT.md for the overnight cross-domain run (Hemanth's brief §8): the frozen decision rule
over the finished domain runs, in the brief's section order, marked provisional until H1's
checks pass. The full spec 005 report is written beside it as report.md."""

from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from connectors.results.confirmation_report import (
    Run,
    _cell,
    _decision,
    _fmt,
    _integrity,
    _wording,
    alias_precision_rows,
    comparisons,
    confirmation_report,
)
from core.retrieval.alias_gate import DomainPrecision

# Query length bands the brief asks latency to be reported by (Qwen tokens).
BANDS = ((0, 32, "≤32"), (33, 128, "33–128"), (129, 10**9, ">128"))


def _default(head: str) -> tuple[str, str]:
    """The default the frozen rule names, and whether TRACE passes the gate, from its outcome
    line: S8t passes (S8 when title context is dropped); S7t or BM25 means it does not."""
    if head.startswith("**S8t is the default"):
        return ("S8" if "Title context: dropped" in head else "S8t"), "yes"
    if head.startswith("**S7t is the default"):
        return "S7t", "no (the fallback, S7t, becomes the default)"
    if head.startswith("**no default change"):
        return "S8t", "no (BM25 stays the default)"
    return "S8t", "no (a clear loss to BM25 needs a generic fix and rerun)"


def _latency_bands(runs: Sequence[Run], system: str) -> list[str]:
    lines = []
    for run in runs:
        if _wording(run) != "original":
            continue
        times = _cell(run, system)["ms_per_question"]
        tokens = run["query_tokens"]
        parts = []
        for low, high, label in BANDS:
            values = [t for q, t in times.items() if low <= tokens.get(q, 0) <= high]
            if values:
                parts.append(f"{label}: p95 {np.percentile(values, 95):.0f} ms (n={len(values)})")
        lines.append(f"- {run['domain']}, {system}: " + "; ".join(parts))
    return lines


def overnight_report(
    runs: Sequence[Run],
    precision: Mapping[str, DomainPrecision],
    usd_per_hour: float,
    notes: Mapping[str, Sequence[str]],
    folder: Path,
) -> None:
    """notes holds the hand-gathered parts by section: cost, missing, decisions, integrity."""
    (folder / "report.md").write_text(confirmation_report(runs, usd_per_hour, precision))
    rows = comparisons(runs)
    failed = sorted(d for d, p in precision.items() if not p.overall.passes)
    decision = _decision(runs, rows, usd_per_hour, precision) if runs else ["**incomplete.**"]
    default, verdict = _default(decision[0]) if runs else ("S8t", "incomplete")
    lost = [r for r in rows if r.system == default and r.against == "S1" and r.clear_loss]
    lines = [
        "# Cross-domain confirmation: overnight run",
        "",
        "**PROVISIONAL until the H1 checks pass** (runs/cross-domain/H1/README.md).",
        "",
        "## 1. Answer",
        "",
        f"Does TRACE pass the cross-domain gate? **{verdict}** (provisional). The frozen rule's "
        f"outcome: {decision[0]} The candidate compared below is {default}; it loses clearly "
        f"to BM25 in {len(lost)} domain-wording pair(s) of "
        f"{len({(r.domain, r.wording) for r in rows})} scored. The reasons are listed in section "
        f"3. The alias graph fails G1 in: {', '.join(failed) or 'none'}.",
        "",
        "## 2. Results: BM25 (S1) against the default",
        "",
        f"Paired gain in evidence recall at 8K, {default} minus S1, 95% interval, questions "
        "improved ↑ and worsened ↓. S7t against S1 is listed too (the fallback).",
        "",
        "| Domain | Wording | Default − S1 | S7t − S1 |",
        "| --- | --- | --- | --- |",
    ]
    for run in runs:
        key = (run["domain"], _wording(run))
        mine = next(
            r
            for r in rows
            if (r.domain, r.wording) == key and r.system == default and r.against == "S1"
        )
        s7t = next(
            r
            for r in rows
            if (r.domain, r.wording) == key and r.system == "S7t" and r.against == "S1"
        )
        lines.append(f"| {key[0]} | {key[1]} | {_fmt(mine)} | {_fmt(s7t)} |")
    lines += [
        "",
        "## 3. Component decisions",
        "",
        *decision[: decision.index("") if "" in decision else None],
        "",
    ]
    lines += ["G1 alias precision (Opus, provisional):", "", *alias_precision_rows(precision), ""]
    title = [r for r in rows if r.system == "S8t" and r.against == "S8"]
    lines += ["Title context, S8t − S8:", ""]
    lines += [f"- {r.domain} ({r.wording}): {_fmt(r)}" for r in title]
    lines += ["", "## 4. Cost and speed", "", *notes.get("cost", []), ""]
    lines += ["Query latency on the c3 by length band:", ""]
    for system in ("S1", default):
        lines += _latency_bands(runs, system)
    lines += ["", "## 5. Integrity", "", *_integrity(runs), *notes.get("integrity", []), ""]
    lines += ["## 6. Missing or excluded", "", *notes.get("missing", []), ""]
    lines += ["## 7. Autonomous decisions", "", *notes.get("decisions", []), ""]
    lines += ["The full spec 005 report, every section: report.md beside this file.", ""]
    (folder / "REPORT.md").write_text("\n".join(lines))
