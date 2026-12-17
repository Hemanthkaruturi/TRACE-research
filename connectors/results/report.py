import json
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from core.retrieval.benchmark import Measurements


def _percentage(value: object) -> str:
    return f"{100 * float(value):.1f}" if isinstance(value, int | float) else "—"


def _number(value: object, digits: int = 2) -> str:
    return f"{float(value):.{digits}f}" if isinstance(value, int | float) else "—"


def write_report(
    directory: Path,
    output: Measurements,
    metadata: dict[str, object],
    splits: dict[str, object],
    stages: Mapping[str, dict[str, str]],
) -> None:
    result = {
        "metadata": metadata,
        "comparisons": output.rows,
        "stages": stages,
        "failures": output.failures,
    }
    (directory / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    (directory / "splits.json").write_text(json.dumps(splits, indent=2) + "\n")
    (directory / "citations.jsonl").write_text(
        "".join(json.dumps(record) + "\n" for record in output.examples)
    )
    lines = [
        "# CPU-only context retrieval pilot",
        "",
        "Published labels score documents. The pilot verifies citations against exact source "
        "spans independently of the relevance labels.",
        "",
    ]
    headline = metadata.get("summary")
    if isinstance(headline, str):
        lines.extend([headline, ""])
    if (directory / "retrieval-scaling.png").is_file():
        lines.extend(["![EnterpriseRAG-Bench quality and cost scaling](retrieval-scaling.png)", ""])
    lines.extend(
        [
            "## Held-out comparisons",
            "",
            "| Corpus | Variant | Scorable | Recall@20 | Recall@50 | Recall@100 | nDCG@10 "
            "| Recall at 8K | p50 ms | p95 ms | USD / 1,000 queries |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in output.rows:
        if row["split"] != "test":
            continue
        numbers = [_percentage(row[key]) for key in ("r20", "r50", "r100", "ndcg10", "r8k")]
        numbers += [_number(row[key]) for key in ("p50_ms", "p95_ms")]
        numbers += [_number(row["usd_per_1k_queries"], 5)]
        values = [str(row[key]) for key in ("dataset", "corpus", "variant", "scorable")]
        lines.append("| " + " | ".join([f"{values[0]} {values[1]}", *values[2:], *numbers]) + " |")
    lines.extend(
        [
            "",
            "Quality columns are percentages. Queries without published evidence labels are "
            "reported separately in the machine-readable results.",
            "",
            "## Stage and ablation decisions",
            "",
            "| Stage | Question | Status | Outcome |",
            "| --- | --- | --- | --- |",
        ]
    )
    lines.extend(
        f"| {key} | {row['question']} | {row['status']} | {row['outcome']} |"
        for key, row in stages.items()
    )
    lines.extend(["", "## Cited evidence and access checks", ""])
    checked = sum(cast("int", row["citations_checked"]) for row in output.rows)
    invalid = sum(cast("int", row["invalid_citations"]) for row in output.rows)
    lines.append(f"Audited {checked:,} candidate citations across runs. Invalid: {invalid:,}.")
    for label, audit in cast("dict[str, dict[str, object]]", metadata.get("access", {})).items():
        lines.append(
            f"- {label}: {audit['leaks']} leaks across {audit['query_personas']} "
            f"query-persona checks and {audit['units_returned']} returned units. "
            f"Filter p95 {_number(audit['filter_p95_ms'], 3)} ms."
        )
    lines.extend(["", "## Inputs, rates, and limits", ""])
    lines.extend(
        [
            f"- Host: {metadata['hardware']}. ONNX thread limit: {metadata['threads']}.",
            f"- Seed: {metadata['seed']}. Git commit: {metadata['git_commit'] or 'unavailable'}.",
            "- Costs use measured process CPU time and a normalized rate of USD 0.714 per "
            "16-vCPU hour. No cloud machine was provisioned.",
            "- Latency includes ranking and packing. Index timings cover backend construction "
            "after corpus preparation. "
            "Index sizes include the Tantivy files or the dense matrix, as applicable.",
            "- The stage deltas, ingestion costs, index sizes, source hashes, quality and timing "
            "metrics, and failure examples are in [results.json](results.json).",
            "- The full research gates remain unverified where they require a teacher, human "
            "judges, reference hardware, or full corpus. Published labels score relevance over "
            "source documents. All inference ran on the laptop CPU.",
            "",
            "### Registered inputs",
            "",
        ]
    )
    for item in cast("list[dict[str, str]]", metadata["licenses"]):
        label = f"{item['name']} at {item['revision']}"
        lines.append(f"- [{label}]({item['source']}) · {item['license']} · {item['decision']}.")
    lines.extend(["", "### Sample retrieval misses", ""])
    relevant_misses = [failure for failure in output.failures if failure["split"] == "test"]
    for failure in relevant_misses[:10]:
        lines.append(
            f"- {failure['dataset']} / {failure['variant']} / {failure['question']}: "
            f"{failure['cause']}."
        )
    (directory / "report.md").write_text("\n".join(lines) + "\n")
