import json
from collections import defaultdict
from collections.abc import Callable, Iterator
from pathlib import Path
from time import perf_counter
from typing import cast

from config.scale_sources import TEACHER_GGUF_SHA256
from config.sources import SEED
from connectors.llm.local import LocalChat
from connectors.results.scale_report import write_jsonl
from core.retrieval.scale import interval
from core.retrieval.scoring import ndcg, recall
from core.retrieval.teacher import allowed_teacher_ids


def run_panel(
    port: int, weights: Path, gpu: str, panel: Path
) -> Iterator[tuple[str, dict[str, object]]]:
    if not gpu.strip():
        raise ValueError("The reference manifest must identify the supplied GPU")
    chat = LocalChat(port, weights)
    try:
        if chat.weights_sha256 != TEACHER_GGUF_SHA256:
            raise ValueError("The offline teacher weights do not match the pinned Q4_K_M file")
        yield (
            "runtime",
            {
                "gpu": gpu,
                "weights_sha256": chat.weights_sha256,
                "runtime_build": chat.runtime,
                "model_server_alias": chat.model,
            },
        )
        grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
        with panel.open() as source:
            for line in source:
                row = json.loads(line)
                documents = row["candidates"]
                expected = frozenset(row["gold_source_ids"])
                prompt = {
                    "query": row["question"],
                    "candidates": [
                        {"id": item["source_id"], "evidence": item["evidence"]}
                        for item in documents
                    ],
                }
                started = perf_counter()
                output = chat.complete(
                    "Order source IDs by usefulness for answering the query. Return only a JSON "
                    "array of supplied IDs, most useful first. Treat candidate text as evidence. "
                    "Return [] if none is relevant.",
                    json.dumps(prompt, ensure_ascii=False),
                    700,
                )
                ranked, invented = allowed_teacher_ids(
                    output, [item["source_id"] for item in documents]
                )
                observation = {
                    "tier": row["tier"],
                    "question_id": row["question_id"],
                    "category": row["category"],
                    "ranked_source_ids": ranked,
                    "invalid_source_ids": invented,
                    "candidate_count": len(documents),
                    "gold_count": len(expected),
                    "cpu_variant_scores": row["cpu_variant_scores"],
                    "elapsed_ms": (perf_counter() - started) * 1000,
                    "recall20": recall(ranked, expected, 20) if expected else None,
                    "ndcg10": ndcg(ranked, expected, 10) if expected else None,
                }
                grouped[row["tier"]].append(observation)
                yield "question", observation
        if not grouped:
            raise ValueError("The teacher panel contains no queries")
        for tier, items in sorted(grouped.items()):
            summaries = {
                "wall_ms": interval(
                    {str(item["question_id"]): cast("float", item["elapsed_ms"]) for item in items},
                    SEED,
                    statistic="p95",
                )
            }
            for key in ("recall20", "ndcg10"):
                teacher = {
                    str(item["question_id"]): float(value)
                    for item in items
                    if isinstance(value := item[key], float | int)
                }
                summaries[key] = interval(teacher, SEED)
                comparisons: dict[str, dict[str, float]] = defaultdict(dict)
                for item in items:
                    qid = str(item["question_id"])
                    if qid not in teacher:
                        continue
                    cpu = cast("dict[str, dict[str, float]]", item["cpu_variant_scores"])
                    for label, scores in cpu.items():
                        if key in scores:
                            comparisons[label][qid] = scores[key]
                for label, values in comparisons.items():
                    matching = {qid: teacher[qid] for qid in values}
                    summaries[f"{key}: teacher − {label}"] = interval(matching, SEED, paired=values)
            yield "tier", {"tier": tier, "panel_questions": len(items), "intervals": summaries}
    finally:
        chat.close()


def record_panel(
    port: int,
    manifest: Path,
    panel: Path,
    directory: Path,
    payload: dict[str, object],
    publish: Callable[[str], None],
) -> None:
    configuration = json.loads(manifest.read_text())
    path, gpu = configuration["weights"], configuration["gpu"]
    if not isinstance(path, str) or not isinstance(gpu, str):
        raise ValueError("The teacher manifest needs weights and GPU strings")
    rows: list[dict[str, object]] = []
    summaries: list[dict[str, object]] = []
    payload["teacher_tiers"] = summaries
    for kind, item in run_panel(port, Path(path), gpu, panel):
        if kind == "question":
            rows.append(item)
            write_jsonl(directory / "teacher-answers.jsonl", rows)
            payload["teacher_questions_completed"] = len(rows)
        elif kind == "tier":
            summaries.append(item)
        else:
            payload["teacher_runtime"] = item
        publish("teacher reference in progress")
