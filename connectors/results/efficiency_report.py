"""The efficiency round's report (spec 006 FR-9). Accuracy comes from the RFC-0006 runs where
a domain passed its equivalence checks, and from the new run where it was re-scored; latency
and S7 always come from the new run. Nothing here runs a system or opens a file."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from config.confirmation import (
    BASELINE,
    INDEX_USD_PER_MILLION_LIMIT,
    P95_LIMIT_MS,
    RESAMPLES,
    SEED,
)
from connectors.results.confirmation_report import (
    Run,
    _decision,
    _fmt,
    _latency,
    _recall,
    _wording,
    comparisons,
)
from core.retrieval.alias_gate import DomainPrecision
from core.retrieval.confirmation import compare

LATENCY_SYSTEMS = ("S1", "S7", "S7t", "S8", "S8t")


@dataclass(frozen=True)
class Scored:
    """One domain and wording: the RFC-0006 run, the new run, and whether it was re-scored."""

    old: Run
    new: Run
    rescore: bool


def merged(item: Scored) -> dict[str, Any]:
    """The run the rule reads: RFC-0006's cells with the new timings, plus the new S7 cell;
    the new run whole when the domain was re-scored."""
    if item.rescore:
        return dict(item.new)
    new_cells = {(c["system"], c["budget"]): c for c in item.new["cells"]}
    cells = [
        c | {"ms_per_question": new_cells[(c["system"], c["budget"])]["ms_per_question"]}
        for c in item.old["cells"]
    ]
    cells += [c for c in item.new["cells"] if c["system"] == "S7"]
    return dict(item.old) | {"cells": cells, "query_tokens": item.new["query_tokens"]}


def _p95(run: Run, system: str) -> str:
    value = _latency(run, system).short_p95_ms
    return "–" if value is None else f"{value:.0f}"


def efficiency_report(
    scored: Sequence[Scored],
    equivalence: Mapping[str, Mapping[str, Any]],
    costs: Mapping[str, tuple[float, float]],
    precision: Mapping[str, DomainPrecision],
    usd_per_hour: float,
    standing: str,
) -> str:
    """equivalence is each domain's check record; costs maps a domain to its indexing cost per
    1M tokens (RFC-0006, this round). The merged runs carry the index costs the rule uses;
    standing is the line saying how far the results are checked."""
    runs = [merged(item) for item in scored]
    decision = _decision(runs, comparisons(runs), usd_per_hour, precision)
    lines = [
        "# Efficiency round (spec 006)",
        "",
        standing,
        "",
        "## 1. Answer under the amended rule",
        "",
        *decision[: decision.index("<!-- warnings -->")],
        "## 2. Equivalence checks",
        "",
        "| Domain | Expansions identical | Lowest vector cosine | Context sets identical "
        "(lowest system) | Verdict |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, record in equivalence.items():
        same, total = record.get("expansions") or (0, 0)
        cosine = record.get("min_cosine")
        shares = [s / t for s, t in (record.get("contexts") or {}).values() if t]
        verdict = (
            "re-scored: " + "; ".join(record["failed"]) if record.get("rescore") else "carried over"
        )
        lines.append(
            f"| {name} | {same} of {total} | "
            f"{'–' if cosine is None else f'{cosine:.6f}'} | "
            f"{'–' if not shares else f'{min(shares):.1%}'} | {verdict} |"
        )
    lines += [
        "",
        "## 3. Indexing cost per 1M tokens (L4)",
        "",
        f"Limit ${INDEX_USD_PER_MILLION_LIMIT:.2f}.",
        "",
        "| Domain | RFC-0006 | This round |",
        "| --- | ---: | ---: |",
        *(f"| {d} | ${old:.4f} | ${new:.4f} |" for d, (old, new) in costs.items()),
        "",
        "## 4. Latency on the c3, p95 ms for queries up to 64 tokens",
        "",
        f"Limit {P95_LIMIT_MS:.0f} ms. RFC-0006 → this round.",
        "",
        "| Domain | Wording | " + " | ".join(LATENCY_SYSTEMS) + " |",
        "| --- | --- |" + " ---: |" * len(LATENCY_SYSTEMS),
    ]
    for item in scored:
        cells = [
            f"{_p95(item.old, s)} → {_p95(item.new, s)}" if s != "S7" else _p95(item.new, s)
            for s in LATENCY_SYSTEMS
        ]
        lines.append(f"| {item.new['domain']} | {_wording(item.new)} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## 5. S7 against BM25 (S1)",
        "",
        "Evidence recall at 8K, S7 − S1, 95% interval, questions improved ↑ and worsened ↓. "
        "These question sets were scored before and their results seen (RFC-0007 §4).",
        "",
    ]
    for run in runs:
        key = (run["domain"], _wording(run), "S7", BASELINE)
        row = compare(key, _recall(run, "S7"), _recall(run, BASELINE), SEED, RESAMPLES)
        lines.append(f"- {run['domain']} ({_wording(run)}): {_fmt(row)}")
    rescored = sorted({item.new["domain"] for item in scored if item.rescore})
    lines += ["", "## 6. Re-scored domains", "", *(f"- {d}" for d in rescored or ["none"]), ""]
    return "\n".join(lines)
