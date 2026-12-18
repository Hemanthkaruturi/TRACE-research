"""The product-brief report, in the method document's template order (spec 004 FR-8)."""

from collections.abc import Mapping, Sequence
from typing import cast

from config.product_brief import BUDGETS
from config.sources import SEED
from connectors.results.environment import environment_line
from core.retrieval.scale import paired_difference

type Row = Mapping[str, object]
_PRIMARY = ("current_recall", "all_values", "evidence_recall", "contamination")
_WORDING = {"question": "original", "question_paraphrase": "paraphrase"}


def _number(value: object, scale: float = 100) -> str:
    return "—" if value is None else f"{cast(float, value) * scale:.1f}"


def _interval(block: Mapping[str, object]) -> str:
    if block.get("value") is None:
        return "—"
    return f"{_number(block['value'])} [{_number(block['low'])}, {_number(block['high'])}]"


def _metric(row: Row, name: str) -> Mapping[str, object]:
    return cast(Mapping[str, Mapping[str, object]], row["metrics"])[name]


def _cells(payload: Mapping[str, object], budget: int) -> list[Row]:
    return [row for row in cast(list[Row], payload["cells"]) if row["budget"] == budget]


def best_system(rows: Sequence[Row]) -> str | None:
    """The tested system (not S1, not a control) with the highest paraphrased current recall."""
    candidates = [
        row
        for row in rows
        if row["wording"] == "question_paraphrase"
        and not str(row["system"]).startswith(("S1 ", "control"))
    ]
    if not candidates:
        return None

    def score(row: Row) -> float:
        block = cast(Mapping[str, object], _metric(row, "current_recall")["interval"])
        return cast(float, block["value"] or 0.0)

    return str(max(candidates, key=score)["system"])


def _main_table(rows: Sequence[Row], mode: str, budget: int) -> list[str]:
    lines = [
        f"### {mode}, {budget:,} tokens",
        "",
        "| System | Wording | Current recall | All values | Evidence recall | Contamination "
        "| Δ current vs BM25 | Δ all values vs BM25 | Better/worse (current) | p95 ms |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: |",
    ]
    order = sorted(
        rows, key=lambda row: (row["wording"] != "question_paraphrase", str(row["system"]))
    )
    for row in order:
        current, values = _metric(row, "current_recall"), _metric(row, "all_values")
        cells = [
            _interval(cast(Mapping[str, object], _metric(row, n)["interval"])) for n in _PRIMARY
        ]
        first = str(row["system"]).startswith("S1")
        delta = [
            "—" if first else _interval(cast(Mapping[str, object], m["versus_bm25"]))
            for m in (current, values)
        ]
        counts = "—" if first else f"{current['improved']}/{current['worse']}"
        p95 = cast(Mapping[str, float], row["latency"])["p95_ms"]
        lines.append(
            f"| {row['system']} | {_WORDING[str(row['wording'])]} | "
            + " | ".join([*cells, *delta, counts])
            + f" | {p95:.0f} |"
        )
    return [*lines, ""]


# Each document-context system and its counterpart without context (spec 004 FR-3).
CONTEXT_PAIRS = tuple(
    (f"{system} with {variant} context", plain)
    for system, plain in (
        ("S8", "S8 S6 + S7 (codename-expanded hybrid)"),
        ("S3 + product match,", "S3 + product match"),
    )
    for variant in ("title", "title and heading")
)


def _context_table(payload: Mapping[str, object]) -> list[str]:
    """Context minus no context, paired per question, for each primary metric."""
    by_key = {
        (row["system"], row["wording"], row["budget"]): row
        for row in cast(list[Row], payload["cells"])
    }
    lines = [
        "### Document context",
        "",
        "Each system with document context minus the same system without it, paired per "
        "question. A drop in contamination is an improvement.",
        "",
        "| System | Wording | Budget | " + " | ".join(_PRIMARY) + " |",
        "| --- | --- | ---: | " + " | ".join("---" for _ in _PRIMARY) + " |",
    ]
    for (framed, plain), wording, budget in (
        (pair, wording, budget)
        for pair in CONTEXT_PAIRS
        for wording in _WORDING
        for budget in sorted(BUDGETS, reverse=True)
    ):
        first, second = by_key.get((framed, wording, budget)), by_key.get((plain, wording, budget))
        if not first or not second:
            continue
        cells = [
            _interval(
                paired_difference(
                    cast(Mapping[str, Mapping[str, float]], first["per_question"]).get(name, {}),
                    cast(Mapping[str, Mapping[str, float]], second["per_question"]).get(name, {}),
                    SEED,
                )
            )
            for name in _PRIMARY
        ]
        lines.append(f"| {framed} | {_WORDING[wording]} | {budget:,} | " + " | ".join(cells) + " |")
    return [*lines, ""] if len(lines) > 6 else []


def _wording_gap(rows: Sequence[Row]) -> list[str]:
    lines = [
        "| System | Current recall: original − paraphrase | All values: original − paraphrase |",
        "| --- | --- | --- |",
    ]
    by_key = {(row["system"], row["wording"]): row for row in rows}
    for system in sorted({row["system"] for row in rows}, key=str):
        original, paraphrase = (
            by_key.get((system, "question")),
            by_key.get((system, "question_paraphrase")),
        )
        if not original or not paraphrase:
            continue
        cells = []
        for name in ("current_recall", "all_values"):
            first = cast(Mapping[str, Mapping[str, float]], original["per_question"]).get(name, {})
            second = cast(Mapping[str, Mapping[str, float]], paraphrase["per_question"]).get(
                name, {}
            )
            cells.append(_interval(paired_difference(first, second, SEED)))
        lines.append(f"| {system} | " + " | ".join(cells) + " |")
    return [*lines, ""]


def _slices(row: Row) -> list[str]:
    lines = [f"#### {row['system']}", ""]
    for name, table in cast(
        Mapping[str, Mapping[str, Mapping[str, object]]], row["slices"]
    ).items():
        lines += [f"*{name}*", "", "| Slice | Values |", "| --- | --- |"]
        for key, values in table.items():
            text = ", ".join(
                f"{k} {_number(v) if k not in {'n', 'questions'} else v}" for k, v in values.items()
            )
            lines.append(f"| {key} | {text} |")
        lines.append("")
    return lines


def _negatives(rows: Sequence[Row]) -> list[str]:
    lines = [
        "| System | Wording | Question | Top-1 score | Threshold | False confidence |",
        "| --- | --- | --- | ---: | ---: | --- |",
    ]
    for row in rows:
        for item in cast(list[Mapping[str, object]], row["negatives"]):
            top = item["top_score"]
            lines.append(
                f"| {row['system']} | {_WORDING[str(row['wording'])]} | {item['id']} | "
                f"{'—' if top is None else f'{cast(float, top):.3f}'} | "
                f"{cast(float, item['threshold']):.3f} | "
                f"{'yes' if item['false_confidence'] else 'no'} |"
            )
    return [*lines, ""]


def _failures(row: Row) -> list[str]:
    lines = [
        f"#### {row['system']} ({_WORDING[str(row['wording'])]})",
        "",
        "| Category | Count | Examples |",
        "| --- | ---: | --- |",
    ]
    for name, item in cast(Mapping[str, Mapping[str, object]], row["failures"]).items():
        examples = "; ".join(cast(list[str], item["examples"]))
        lines.append(f"| {name} | {item['count']} | {examples} |")
    return [*lines, ""]


def _chat_slice(payload: Mapping[str, object]) -> list[str]:
    """Share of the chat export's evidence found, per system, wording and budget (FR-11)."""
    lines = [
        "| System | Wording | " + " | ".join(f"{b:,} tokens" for b in sorted(BUDGETS)) + " |",
        "| --- | --- |" + " ---: |" * len(BUDGETS),
    ]
    found: dict[tuple[str, str], dict[int, str]] = {}
    count = 0
    for row in cast(list[Row], payload["cells"]):
        files = cast(Mapping[str, Mapping[str, Mapping[str, float]]], row["slices"])["file type"]
        if "json" in files:
            key = (str(row["system"]), _WORDING[str(row["wording"])])
            found.setdefault(key, {})[cast(int, row["budget"])] = _number(files["json"]["found"])
            count = int(files["json"]["n"])
    for (system, wording), by_budget in sorted(found.items(), key=lambda item: item[0][::-1]):
        cells = " | ".join(by_budget.get(b, "—") for b in sorted(BUDGETS))
        lines.append(f"| {system} | {wording} | {cells} |")
    return [f"Evidence items in the chat export: {count}.", "", *lines, ""]


def _takeaways(payload: Mapping[str, object], rows: Sequence[Row]) -> list[str]:
    """Each paired interval against S1 that excludes zero, then contamination (FR-11)."""
    lines = [f"At {max(BUDGETS):,} tokens, {payload['mode']} mode.", ""]
    for wording in ("question_paraphrase", "question"):
        clear = []
        for row in rows:
            if row["wording"] != wording or str(row["system"]).startswith("S1 "):
                continue
            for name in _PRIMARY:
                delta = cast(Mapping[str, float | None], _metric(row, name)["versus_bm25"])
                low, high = delta.get("low"), delta.get("high")
                if low is None or high is None or low <= 0 <= high:
                    continue
                better = (low > 0) != (name == "contamination")
                clear.append(
                    f"{row['system']}: {name.replace('_', ' ')} "
                    f"{'better' if better else 'worse'} than BM25, "
                    f"{_interval(cast(Mapping[str, object], delta))}"
                )
        lines.append(f"- **{_WORDING[wording].capitalize()} wording:**")
        lines += [f"  - {item}" for item in clear] or ["  - No interval excludes zero."]
    lowest = min(
        rows,
        key=lambda row: (
            cast(
                float,
                cast(Mapping[str, object], _metric(row, "contamination")["interval"])["value"],
            )
            or 0.0
        ),
    )
    level = cast(Mapping[str, object], _metric(lowest, "contamination")["interval"])
    lines += [
        f"- **Contamination:** lowest is {lowest['system']} "
        f"({_WORDING[str(lowest['wording'])]}), {_interval(level)}.",
        "",
    ]
    return lines


def product_report(payload: Mapping[str, object]) -> str:
    mode = str(payload["mode"])
    package = cast(Mapping[str, object], payload["package"])
    top = max(BUDGETS)
    rows = _cells(payload, top)
    best = best_system(rows)
    chosen = [
        r
        for r in rows
        if r["wording"] == "question_paraphrase" and r["system"] in {"S1 BM25", best}
    ]
    lines = [
        f"# Product-brief retrieval: {package['name']}, {mode}",
        "",
        "## 1. Setup",
        "",
        f"- Package: {package['name']} (`{package['folder']}/corpus`, SHA-256 "
        f"`{str(package['corpus_sha256'])[:16]}…`), {package['kind']}",
        f"- Questions: `eval/questions.jsonl` SHA-256 "
        f"`{str(package.get('questions_sha256', 'not recorded'))[:16]}…`",
        f"- Parser failures: {package['parser_failures'] or 'none'}",
        f"- Commit `{payload['git_commit']}`, seed {payload['seed']}, host {payload['hardware']}",
        f"- {environment_line(payload)}",
        f"- Budgets: {', '.join(f'{b:,}' for b in BUDGETS)} tokens of the bge-micro tokenizer",
        "- Models: "
        + ", ".join(
            f"{item['name']} @ {str(item['revision'])[:10]}"
            for item in cast(list[Mapping[str, object]], payload["licenses"])
        ),
        "- Cross-fitting: odd and even questions, both wordings in one fold; the "
        "false-confidence threshold is the 10th percentile of the tuning fold's top-1 scores.",
        "",
        "## 2. Main table",
        "",
        "Values are percentages with 95% intervals; Δ are paired differences against S1 BM25.",
        "",
    ]
    for budget in sorted(BUDGETS, reverse=True):
        lines += _main_table(_cells(payload, budget), mode, budget)
    lines += _context_table(payload)
    failed = cast(list[Mapping[str, str]], payload.get("failed_cells", []))
    lines += [
        "Failed cells: "
        + (", ".join(f"{c['system']} ({c['wording']}): {c['failed']}" for c in failed) or "none"),
        "",
    ]
    lines += ["## 3. Wording gap", "", f"At {top:,} tokens.", "", *_wording_gap(rows)]
    lines += [
        "## 4. Slices",
        "",
        f"Paraphrased wording at {top:,} tokens; S1 and the system with the highest "
        f"paraphrased current recall ({best}).",
        "",
    ]
    for row in chosen:
        lines += _slices(row)
    lines += ["### Chat export", "", *_chat_slice(payload)]
    lines += [
        "## 5. Negatives",
        "",
        "Listed for reference only: false confidence is not a decision metric. With the "
        "threshold at the 10th percentile of answerable top-1 scores, top scores barely "
        "separate answerable from unanswerable questions, and 3 negatives are too few to "
        "measure (spec 004 FR-5).",
        "",
        *_negatives(rows),
    ]
    lines += ["## 6. Failure analysis", "", "Label issues are left for review.", ""]
    for row in chosen:
        lines += _failures(row)
    lines += [
        "## 7. Cost and latency",
        "",
        "| System | Wording | Index bytes | Build s | USD per 1M tokens | USD per 1K queries "
        "| p50 ms | p95 ms |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        cost, speed = (
            cast(Mapping[str, float], row["cost"]),
            cast(Mapping[str, float], row["latency"]),
        )
        lines.append(
            f"| {row['system']} | {_WORDING[str(row['wording'])]} | {cost['index_bytes']:,.0f} | "
            f"{cost['build_elapsed_s']:.1f} | {cost['index_usd_per_1m_tokens']:.4f} | "
            f"{cost['usd_per_1k_queries']:.4f} | {speed['p50_ms']:.0f} | {speed['p95_ms']:.0f} |"
        )
    lines += [
        "",
        "Unit lengths (tokens) per source:",
        "",
        "| Splitting | Source | Units | p10 | p50 | p90 | max |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for splitting, table in cast(
        Mapping[str, Mapping[str, Mapping[str, float]]], payload["unit_lengths"]
    ).items():
        for source, item in table.items():
            lines.append(
                f"| {splitting} | {source} | {item['units']:.0f} | {item['p10']:.0f} | "
                f"{item['p50']:.0f} | {item['p90']:.0f} | {item['p100']:.0f} |"
            )
    lines += [
        "",
        "## 8. Integrity",
        "",
        "| System | Wording | Citations checked | Invalid | Persona checks | Unauthorized units |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        audit = cast(Mapping[str, int], row["audit"])
        lines.append(
            f"| {row['system']} | {_WORDING[str(row['wording'])]} | "
            f"{audit.get('unique_unit_citations_checked', 0)} | "
            f"{audit.get('invalid_citations', 0)} | "
            f"{audit.get('query_personas', 0)} | {audit.get('unauthorized_units', 0)} |"
        )
    book = cast(Mapping[str, object], payload["codenames"])
    built = cast(Mapping[str, Mapping[str, object]], book["built"])
    lines += [
        "",
        "Codename dictionary built at ingest: "
        + ", ".join(f"{code} → {item['product']}" for code, item in built.items()),
        "",
        "## 9. Takeaways and open questions",
        "",
        *_takeaways(payload, rows),
    ]
    return "\n".join(lines)
