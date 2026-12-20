"""The cross-domain confirmation report (spec 005 FR-11): RFC-0006 §2's sections in order, then
the gate records. It reads finished domain runs; nothing here runs a system."""

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from config.confirmation import (
    BASELINE,
    LONG_QUERY_TARGET_MS,
    PRIMARY_BUDGET,
    RESAMPLES,
    SEED,
    SHORT_QUERY_TOKENS,
)
from core.retrieval.alias_gate import DomainPrecision
from core.retrieval.confirmation import (
    Comparison,
    Decision,
    Latency,
    compare,
    decide,
    domain_average,
    latency,
)

type Run = Mapping[str, Any]
SECTIONS = (
    "## 1. Decision",
    "## 2. Paired differences against BM25",
    "## 3. Alias graph",
    "## 4. Cost, latency and crowding",
    "## 5. Failure analysis",
    "## 6. Integrity",
    "## 7. Warnings",
    "## Gate records",
)
# Carried from Aster 7 v2.1 (Hemanth, 2026-12-18): watched in every domain.
CARRIED = (
    "Aster 7 v2.1, S8 with title context against S8, paraphrases at 8K: evidence recall "
    "-5.9 [-12.8, 0.4] while current recall rose +5.3 [0.0, 13.2] "
    "(runs/product-haystack-v21-1a54f7b-c3)."
)
COMPARED = ("S1t", "S7t", "S8", "S8t", "C1")
# Paired comparisons beyond BM25: the alias graph (rule 2) and title context on S8 (rule 3).
AGAINST = (("S8t", "S7t"), ("S8t", "S8"))


def _cell(run: Run, system: str, budget: int = PRIMARY_BUDGET) -> Run:
    for cell in run["cells"]:
        if cell["system"] == system and cell["budget"] == budget:
            found: Run = cell
            return found
    raise KeyError(f"{run['domain']} has no {system} cell at {budget}")


def _recall(run: Run, system: str) -> dict[str, float]:
    return {qid: s["recall"] for qid, s in _cell(run, system)["per_question"].items()}


def _wording(run: Run) -> str:
    return str(run.get("wording", "original"))


def comparisons(runs: Sequence[Run]) -> list[Comparison]:
    rows = []
    for run in runs:
        base = _recall(run, BASELINE)
        for system in COMPARED:
            key = (run["domain"], _wording(run), system, BASELINE)
            rows.append(compare(key, _recall(run, system), base, SEED, RESAMPLES))
        for system, against in AGAINST:
            key = (run["domain"], _wording(run), system, against)
            rows.append(compare(key, _recall(run, system), _recall(run, against), SEED, RESAMPLES))
    return rows


def _fmt(row: Comparison) -> str:
    return f"{row.value:+.1f} [{row.low:+.1f}, {row.high:+.1f}] ({row.improved}↑ {row.worsened}↓)"


def _usd_per_million(run: Run, usd_per_hour: float) -> float | None:
    """Indexing cost of the run that embedded the units (this run, or the one it reused)."""
    costs = run.get("index_costs") or {}
    seconds, tokens = costs.get("s7t_seconds"), costs.get("s7t_tokens")
    if not seconds or not tokens:
        return None
    return float(seconds / 3600 * usd_per_hour / tokens * 1e6)


def _latency(run: Run, system: str) -> Latency:
    cell = _cell(run, system)
    return latency(cell["ms_per_question"], run["query_tokens"])


def _short_p95(runs: Sequence[Run], system: str) -> float:
    """The slowest domain's p95 over queries up to SHORT_QUERY_TOKENS tokens."""
    values = [v for run in runs if (v := _latency(run, system).short_p95_ms) is not None]
    return max(values) if values else float("inf")


def _decision(
    runs: Sequence[Run],
    rows: list[Comparison],
    usd_per_hour: float,
    precision: Mapping[str, DomainPrecision],
) -> list[str]:
    original = [run for run in runs if _wording(run) == "original"]
    average = {}
    measured = [
        system
        for system in ("S8t", "S7t", "S8", "S7")
        if all(any(c["system"] == system for c in run["cells"]) for run in runs)
    ]
    for system in measured:
        gaps = {}
        for run in original:
            base, other = _recall(run, BASELINE), _recall(run, system)
            gaps[run["domain"]] = {q: other[q] - base[q] for q in base}
        average[system] = domain_average(gaps, SEED, RESAMPLES)
    p95 = {s: _short_p95(runs, s) for s in measured}
    costs = [c for run in runs if (c := _usd_per_million(run, usd_per_hour)) is not None]
    failed = [domain for domain, found in precision.items() if not found.overall.passes]
    decision: Decision = decide(rows, average, p95, max(costs) if costs else float("inf"), failed)
    lines = [f"**{decision.outcome}.** Title context: {decision.title_context}."]
    lines += [f"- {reason}" for reason in decision.reasons]
    for system, (value, low, high) in average.items():
        lines.append(f"- {system} average gain over BM25: {value:+.1f} [{low:+.1f}, {high:+.1f}]")
    wins = ", ".join(f"{w.domain} ({w.wording})" for w in decision.wins) or "none"
    lines.append(f"- Wins kept after Holm: {wins}.")
    warnings = [
        f"- {r.domain} ({r.wording}), {r.system} − {r.against}: {_fmt(r)}"
        for r in decision.warnings
    ]
    return [*lines, "", "<!-- warnings -->", *warnings]


def _differences(runs: Sequence[Run], rows: list[Comparison]) -> list[str]:
    lines = [
        f"Recall at {PRIMARY_BUDGET:,} tokens minus S1 BM25's, in points, with a 95% interval "
        f"over {RESAMPLES:,} resamples and the questions improved and worsened.",
        "",
        "| Domain | Wording | " + " | ".join(COMPARED) + " |",
        "| --- | --- |" + " ---: |" * len(COMPARED),
    ]
    for run in runs:
        by = {
            r.system: r
            for r in rows
            if (r.domain, r.wording, r.against) == (run["domain"], _wording(run), BASELINE)
        }
        cells = " | ".join(_fmt(by[s]) for s in COMPARED)
        lines.append(f"| {run['domain']} | {_wording(run)} | {cells} |")
    return [*lines, "", "Title context on S8 (rule 3):", "", *title_rows(rows)]


def alias_precision_rows(precision: Mapping[str, DomainPrecision]) -> list[str]:
    """G1's settled alias precision by domain and by alias kind (45 of 50 to pass)."""
    if not precision:
        return ["Sampled precision: not rated yet (G1)."]
    lines = [
        "Sampled precision, rated by Opus in two passes, provisional until H1's check "
        "(G1 passes at 45 of 50):",
        "",
        "| Domain | Precision | G1 | By kind |",
        "| --- | --- | --- | --- |",
    ]
    for domain, found in sorted(precision.items()):
        kinds = "; ".join(f"{kind} {share}" for kind, share in found.by_kind.items())
        verdict = "pass" if found.overall.passes else "fail"
        lines.append(f"| {domain} | {found.overall} | {verdict} | {kinds} |")
    return lines


def _aliases(
    runs: Sequence[Run], rows: list[Comparison], precision: Mapping[str, DomainPrecision]
) -> list[str]:
    lines = [
        "| Domain | Wording | Aliases by kind | Ambiguous | Lineage | S8t − S7t |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for run in runs:
        alias = next(
            r
            for r in rows
            if (r.domain, r.wording, r.against) == (run["domain"], _wording(run), "S7t")
        )
        kinds = ", ".join(f"{k} {v}" for k, v in sorted(run["aliases"].items())) or "none found"
        lines.append(
            f"| {run['domain']} | {_wording(run)} | {kinds} | {run['ambiguous_aliases']} "
            f"| {run['lineage_links']} | {_fmt(alias)} |"
        )
    return [*lines, "", *alias_precision_rows(precision)]


def _costs(runs: Sequence[Run], usd_per_hour: float) -> list[str]:
    lines = [
        "| Domain | System | p50 ms | p95 ms | Distinct files | Largest file share | Units |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for run in runs:
        for cell in (c for c in run["cells"] if c["budget"] == PRIMARY_BUDGET):
            scores = list(cell["per_question"].values())
            files = np.mean([s["distinct_files"] for s in scores])
            share = np.mean([s["top_file_share"] for s in scores])
            lines.append(
                f"| {run['domain']} | {cell['system']} | {cell['p50_ms']:.0f} "
                f"| {cell['p95_ms']:.0f} | {files:.1f} | {share:.0%} | {cell['units']:,} |"
            )
    lines += [
        "",
        f"Latency by query length in Qwen tokens: p50 / p95 ms (questions). The limit applies "
        f"to queries up to {SHORT_QUERY_TOKENS} tokens; longer ones are held to "
        f"{LONG_QUERY_TARGET_MS:.0f} ms as a warning. Qwen reads at most its 272-token cap of "
        "a query, instruction included; BM25 always gets the whole query.",
        "",
        "| Domain | System | Bands | p95 up to 64 | p95 over 64 | Queries cut by the cap |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for run in runs:
        for system in ("S7t", "S8", "S8t"):
            found = _latency(run, system)
            bands = "; ".join(
                f"{b.label}: {b.p50_ms:.0f} / {b.p95_ms:.0f} ({b.questions})" for b in found.bands
            )
            lines.append(
                f"| {run['domain']} | {system} | {bands} "
                f"| {_ms(found.short_p95_ms)} | {_ms(found.long_p95_ms)} "
                f"| {_share(run['queries_cut'], run['questions'])} |"
            )
    lines.append("")
    for run in runs:
        cost = _usd_per_million(run, usd_per_hour)
        device = run.get("index_device", run.get("device", "?"))
        index = (
            f"${cost:.4f} per 1M tokens on {device} at ${usd_per_hour}/h"
            if cost is not None
            else "no indexing time recorded"
        )
        lines.append(
            f"- {run['domain']}, queries on {run.get('device', '?')}: indexing {index}; "
            f"wall time {run.get('wall_seconds', 0):.0f} s."
        )
    return lines


def _share(part: int, whole: int) -> str:
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "—"


def _ms(value: float | None) -> str:
    return "—" if value is None else f"{value:.0f}"


def fallback_warnings(rows: Sequence[Comparison]) -> list[str]:
    """S7t is the default if the alias graph fails rule 2, so any domain where it scores below
    BM25 is listed, even without a clear loss."""
    return [
        f"- S7t, the fallback default if the alias graph fails rule 2, is below S1 in "
        f"{r.domain} ({r.wording}): {_fmt(r)}"
        for r in rows
        if r.system == "S7t" and r.against == BASELINE and r.value < 0
    ]


def title_rows(rows: Sequence[Comparison]) -> list[str]:
    return [
        f"- S8t − S8 (title context) in {r.domain} ({r.wording}): {_fmt(r)}"
        for r in rows
        if (r.system, r.against) == ("S8t", "S8")
    ]


def latency_warnings(runs: Sequence[Run]) -> list[str]:
    lines = []
    for run in runs:
        for system in ("S7t", "S8t"):
            slow = _latency(run, system).long_p95_ms
            if slow is not None and slow > LONG_QUERY_TARGET_MS:
                lines.append(
                    f"- {run['domain']}, {system}: p95 {slow:.0f} ms on queries over "
                    f"{SHORT_QUERY_TOKENS} tokens, over the {LONG_QUERY_TARGET_MS:.0f} ms target"
                )
    return lines


def _failures(runs: Sequence[Run]) -> list[str]:
    lines = []
    for run in runs:
        s1, s8 = _recall(run, BASELINE), _recall(run, "S8t")
        groups = {
            "S8t found less than S1": [q for q in s1 if s8[q] < s1[q]],
            "S1 found less than S8t": [q for q in s1 if s8[q] > s1[q]],
            "both found nothing": [q for q in s1 if s1[q] == s8[q] == 0],
        }
        lines += [f"**{run['domain']}**", ""]
        for name, ids in groups.items():
            lines.append(f"- {name}: {len(ids)} (for example {', '.join(ids[:2]) or 'none'})")
        lines.append("")
    return lines


def _integrity(runs: Sequence[Run]) -> list[str]:
    lines = [
        "| Domain | System | Citations checked | Invalid | Access control |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for run in runs:
        for cell in (c for c in run["cells"] if c["budget"] == PRIMARY_BUDGET):
            lines.append(
                f"| {run['domain']} | {cell['system']} | {cell.get('citations_checked', '—')} "
                f"| {cell.get('citations_invalid', '—')} | {_access(cell.get('access'))} |"
            )
    return lines


def _access(audit: Mapping[str, int] | None) -> str:
    if not audit:
        return "not applicable: no permissions"
    return (
        f"{audit['unauthorized_units']} unauthorised of {audit['returned_units']:,} units "
        f"over {audit['query_personas']:,} persona queries"
    )


def _gates(runs: Sequence[Run]) -> list[str]:
    lines = []
    for run in runs:
        failures = ", ".join(f"{k} {v}" for k, v in run["parse_failures"].items()) or "none"
        excluded = ", ".join(f"{k} {v}" for k, v in run["excluded"].items()) or "none"
        left_out = run.get("documents_excluded") or {}
        documents = ", ".join(f"{k} {v}" for k, v in left_out.items()) or "none"
        lines.append(
            f"- {run['domain']}: {run['documents']:,} documents, {run['questions']} questions; "
            f"parse failures {failures}; documents excluded: {documents}; "
            f"questions excluded: {excluded}."
        )
    return lines


def confirmation_report(
    runs: Sequence[Run],
    usd_per_hour: float,
    precision: Mapping[str, DomainPrecision] | None = None,
) -> str:
    """precision is each domain's settled G1 alias precision, by domain name."""
    precision = precision or {}
    rows = comparisons(runs)
    lines = ["# Cross-domain confirmation", ""]
    if not all(run.get("frozen") for run in runs):
        lines += [
            "**Dry run.** These runs predate the freeze (G0): they test the pipeline and decide "
            "nothing (spec 005 FR-12).",
            "",
        ]
    decision = _decision(runs, rows, usd_per_hour, precision)
    cut = decision.index("<!-- warnings -->")
    body = (
        decision[:cut],
        _differences(runs, rows),
        _aliases(runs, rows, precision),
        _costs(runs, usd_per_hour),
        _failures(runs),
        _integrity(runs),
        [
            f"- Carried: {CARRIED}",
            *decision[cut + 1 :],
            *fallback_warnings(rows),
            *latency_warnings(runs),
        ],
        _gates(runs),
    )
    for title, section in zip(SECTIONS, body, strict=True):
        lines += [title, "", *section, ""]
    return "\n".join(lines)
