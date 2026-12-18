import json
import resource
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import cast

from connectors.results.environment import environment_line
from core.retrieval.scale import reviewed_subsets


@dataclass
class ScaleRun:
    payload: dict[str, object]
    stages: dict[str, dict[str, object]]
    directory: Path

    def stage(self, name: str, status: str, detail: str) -> None:
        self.stages[name] = {"status": status, "detail": detail}

    def publish(self, status: str) -> None:
        self.payload["status"] = status
        self.payload["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        publish(self.directory, self.payload)


def write_text(path: Path, text: str) -> None:
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(text)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(path: Path, data: object) -> None:
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def write_jsonl(path: Path, data: Sequence[Mapping[str, object]]) -> None:
    write_text(
        path,
        "".join(json.dumps(dict(row), ensure_ascii=False, allow_nan=False) + "\n" for row in data),
    )


def read_pilot_split(path: Path) -> list[str]:
    field = json.loads(path.read_text())["EnterpriseRAG-Bench"]
    values = field["dev"] + field["test"]
    if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
        raise ValueError("Expected question IDs in the pilot split manifest")
    return cast("list[str]", values)


def _summary(data: object, key: str) -> str:
    if not isinstance(data, dict) or not isinstance(data.get(key), dict):
        return "—"
    item = data[key]
    value = item.get("value")
    low = item.get("low")
    high = item.get("high")
    if not all(isinstance(v, int | float) for v in (value, low, high)):
        return "—"
    if key in {"wall_ms", "added_ms"}:
        return f"{value:.1f} [{low:.1f}, {high:.1f}]"
    return f"{value:.1%} [{low:.1%}, {high:.1%}]"


def _follow_up_tables(
    payload: Mapping[str, object], comparisons: Sequence[Mapping[str, object]]
) -> list[str]:
    """Overlap thirds, paraphrase differences and the reranker rule (spec 003 FR-5, FR-6)."""
    measured = [row for row in comparisons if "slices" in row]
    lines: list[str] = []
    if "overlap_cuts" in payload:
        low, high = cast("list[float]", payload["overlap_cuts"])
        lines.extend(
            [
                "",
                "## By question–document word overlap",
                "",
                f"Thirds of the original labelled questions: low below {low:.2f}, high from "
                f"{high:.2f}. Paraphrases are binned with the same cut points. "
                "Cells show recall at 8K / nDCG@10.",
                "",
                "| Cohort | Variant | Low | Mid | High |",
                "| --- | --- | ---: | ---: | ---: |",
            ]
        )
        for row in measured:
            slices = cast("dict[str, dict[str, object]]", row["slices"])
            cells = [
                f"{_summary(slices.get(f'overlap/{name}'), 'recall8k')} / "
                f"{_summary(slices.get(f'overlap/{name}'), 'ndcg10')}"
                for name in ("low", "mid", "high")
            ]
            lines.append(f"| {row['cohort']} | {row['variant']} | {' | '.join(cells)} |")
    deltas = [row for row in measured if "paraphrase_minus_original" in row]
    if deltas:
        lines.extend(
            [
                "",
                "## Paraphrased minus original questions",
                "",
                "Paired by question ID over the rewrites that passed the check.",
                "",
                "| Tier | Variant | Recall at 8K | nDCG@10 |",
                "| --- | --- | ---: | ---: |",
            ]
        )
        for row in deltas:
            change = row["paraphrase_minus_original"]
            lines.append(
                f"| {row['tier']} | {row['variant']} | {_summary(change, 'recall8k')} | "
                f"{_summary(change, 'ndcg10')} |"
            )
    lines.extend(_reviewed_tables(payload))
    rules = cast("dict[str, object]", payload.get("reranker_rule", {}))
    if rules:
        lines.extend(["", "## Corrected reranker rule (RFC-0003 §4)", ""])
        for tier, rule in rules.items():
            if isinstance(rule, dict):
                lines.append(
                    f"- **{tier}** · input {rule['input']}; nDCG@10 gain "
                    f"{_summary(rule, 'ndcg10_gain')}; added p95 {rule['added_p95_ms']:.1f} ms; "
                    f"{'kept' if rule['kept'] else 'not kept'}."
                )
    return lines


def _reviewed_tables(payload: Mapping[str, object]) -> list[str]:
    """Paraphrased results on the rewrites accepted in review, then the unreviewed rest."""
    review = cast("dict[str, object] | None", payload.get("reviewed_paraphrases"))
    if not review:
        return []
    lines = [
        "",
        "## Paraphrases accepted in review",
        "",
        f"Decisions from `{review['source']}`: {review['accepted']} accepted and "
        f"{review['rejected']} rejected. Decisions rest on the accepted table; the unreviewed "
        "table holds the other rewrites that passed the check and is provisional. Cells show "
        "the value, then paired differences against the original wording and against BM25.",
    ]
    subsets = cast("list[dict[str, object]]", review["subsets"])
    for label in ("accepted", "unreviewed"):
        lines += [
            "",
            f"### {label.capitalize()}",
            "",
            "| Tier | Variant | n | Recall at 8K | − original | − BM25 "
            "| nDCG@10 | − original | − BM25 |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for entry in (item for item in subsets if item["subset"] == label):
            cells = [
                cell
                for metric in ("recall8k", "ndcg10")
                for cell in (
                    _summary(entry, metric),
                    _summary(entry["minus_original"], metric),
                    _summary(entry["minus_bm25"], metric),
                )
            ]
            lines.append(
                f"| {entry['tier']} | {entry['variant']} | {entry['n']} | {' | '.join(cells)} |"
            )
    return lines


def review_fixes_run(fixes_run: Path, decisions: Path, output: Path, seed: int) -> None:
    """Rewrite a finished fixes run's report with Hemanth's review decisions (FR-8)."""
    payload = json.loads((fixes_run / "results.json").read_text())
    chosen: dict[str, set[str]] = {"accept": set(), "reject": set()}
    for line in decisions.read_text().splitlines():
        row = json.loads(line)
        if row["decision"] not in chosen:
            raise ValueError(f"{row['id']}: decision must be accept or reject")
        chosen[row["decision"]].add(row["id"])
    rows = cast("list[dict[str, object]]", payload["comparisons"])
    payload["reviewed_paraphrases"] = {
        "source": str(decisions),
        "accepted": len(chosen["accept"]),
        "rejected": len(chosen["reject"]),
        "subsets": reviewed_subsets(
            rows, frozenset(chosen["accept"]), frozenset(chosen["reject"]), seed
        ),
    }
    payload["reviewed_from"] = str(fixes_run)
    output.mkdir(parents=True, exist_ok=False)
    publish(output, payload)


def _gpu_tables(payload: Mapping[str, object]) -> list[str]:
    """Spec 004 T011: cost per 1M indexed tokens on the GPU and the c3 CPU, then quality."""
    timings = cast("list[dict[str, object]]", payload.get("gpu_indexing", []))
    if not timings:
        return []
    cpu = cast("dict[str, object]", payload["cpu_reference"])
    lines = [
        "",
        "## Qwen3-0.6B indexing cost on one L4 GPU",
        "",
        "Embedding the 10M units at 384 dimensions; GPU warm-up is timed apart and excluded.",
        "",
        "| Host | Weights | Tokens | Seconds | USD per hour | USD per 1M tokens |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
        f"| c3 CPU, {cpu['fixes_run']} | int8 | {cpu['tokens']:,} | "
        f"{float(cast('float', cpu['build_elapsed_s'])):,.0f} | — | "
        f"{float(cast('float', cpu['usd_per_1m_tokens'])):.4f} |",
    ]
    for row in timings:
        lines.append(
            f"| L4 GPU | {row['label']} | {row['tokens']:,} | "
            f"{float(cast('float', row['seconds'])):,.0f} | {row['usd_per_hour']} | "
            f"{float(cast('float', row['usd_per_1m_tokens'])):.4f} |"
        )
    checks = cast("list[dict[str, object]]", payload.get("precision_check", []))
    if checks:
        lines.extend(
            [
                "",
                "### Does int8 retrieve as well as full precision?",
                "",
                "10M holdout questions, original wording. Difference rows are paired per "
                "question; the GPU − CPU rows should be near zero.",
                "",
                "| Weights | Variant | Recall at 8K | nDCG@10 |",
                "| --- | --- | ---: | ---: |",
            ]
        )
        for row in checks:
            lines.append(
                f"| {row['weights']} | {row['variant']} | {_summary(row, 'recall8k')} | "
                f"{_summary(row, 'ndcg10')} |"
            )
    return lines


def publish(directory: Path, payload: dict[str, object]) -> None:
    write_json(directory / "results.json", payload)
    cohorts = cast("dict[str, dict[str, object]]", payload.get("cohorts", {}))
    stages = cast("dict[str, dict[str, object]]", payload["stages"])
    lines = [
        f"# Scale benchmark — {payload['phase']}",
        "",
        f"Run status: **{payload['status']}**. Code commit `{payload['git_commit']}`.",
        "",
        environment_line(payload),
        "",
        "## Question accounting",
        "",
    ]
    for label, cohort in cohorts.items():
        lines.append(
            f"- **{label}** · {cohort['questions']} questions, {cohort['labeled']} with document "
            f"labels, {cohort['unlabeled']} without, "
            f"{len(cast('list[str]', cohort['unresolved_document_ids']))} unresolved source IDs."
        )
    lines.extend(["", "## Measurements and prerequisites", ""])
    for key, stage in stages.items():
        lines.append(f"- **{key}** · {stage['status']}. {stage['detail']}")
    comparisons = cast("list[dict[str, object]]", payload.get("comparisons", []))
    if comparisons:
        lines.extend(
            [
                "",
                "## Retrieval comparisons",
                "",
                "Values in brackets are 95% bootstrap intervals. Recall is document recall at an "
                "8,000-token evidence budget. Query latency uses the p95 in milliseconds.",
                "",
                "| Cohort | Variant | Recall at 8K | nDCG@10 | Query p95 (ms) |",
                "| --- | --- | ---: | ---: | ---: |",
            ]
        )
        for row in comparisons:
            if "failed" in row:
                lines.append(
                    f"| {row['cohort']} | {row['variant']} | failed: {row['failed']} | | |"
                )
                continue
            metrics = row["metrics"]
            lines.append(
                f"| {row['cohort']} | {row['variant']} | {_summary(metrics, 'recall8k')} | "
                f"{_summary(metrics, 'ndcg10')} | {_summary(metrics, 'wall_ms')} |"
            )
        lines.extend(_follow_up_tables(payload, comparisons))
    lines.extend(_gpu_tables(payload))
    profiles = cast("list[dict[str, object]]", payload.get("reranker_profiles", []))
    if profiles:
        lines.extend(
            [
                "",
                "## Top-50 reranker profiles",
                "",
                "| Setting | Queries | Added p95 (ms) | nDCG@10 | Meets quality and latency gate |",
                "| --- | ---: | ---: | ---: | --- |",
            ]
        )
        for row in profiles:
            lines.append(
                f"| {row['setting']} | {row['queries']} | {_summary(row, 'added_ms')} | "
                f"{_summary(row, 'ndcg10')} | {row['gate']} |"
            )
    lines.extend(
        [
            "",
            "Per-query observations, settings, and license records are in "
            "[results.json](results.json).",
        ]
    )
    write_text(directory / "report.md", "\n".join(lines) + "\n")
