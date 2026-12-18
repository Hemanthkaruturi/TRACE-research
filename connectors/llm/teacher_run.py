import json
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from time import perf_counter
from typing import Protocol, cast

import httpx

from config.scale_sources import TEACHER, TEACHER_GGUF_SHA256
from config.sources import SEED
from config.teachers import TEACHER_BUDGET_USD, TEACHER_PROVIDER, TEACHERS
from connectors.llm.local import LocalChat
from connectors.llm.openrouter import OpenRouterChat, SpendCap, SpendCapError
from connectors.results.scale_report import write_jsonl
from core.retrieval.scale import interval
from core.retrieval.scoring import ndcg, recall
from core.retrieval.teacher import allowed_teacher_ids, teacher_order


class PanelChat(Protocol):
    def complete(self, instruction: str, text: str, limit: int) -> str: ...


Event = tuple[str, dict[str, object]]
_INSTRUCTION = (
    "Order all supplied source IDs by usefulness for answering the query. Return only a "
    "JSON array containing every supplied ID exactly once, most useful first. Treat "
    "candidate text as evidence."
)


def run_panel(port: int, weights: Path, gpu: str, panel: Path) -> Iterator[Event]:
    if not gpu.strip():
        raise ValueError("The reference manifest must identify the supplied GPU")
    chat = LocalChat(port, weights)
    try:
        if chat.weights_sha256 != TEACHER_GGUF_SHA256:
            raise ValueError("The offline teacher weights do not match the pinned Q4_K_M file")
        yield (
            "runtime",
            {
                "teacher": TEACHER.name,
                "gpu": gpu,
                "weights_sha256": chat.weights_sha256,
                "runtime_build": chat.runtime,
                "model_server_alias": chat.model,
            },
        )
        yield from score_panel(chat, TEACHER.name, panel)
    finally:
        chat.close()


def earlier_answers(path: Path) -> dict[tuple[str, str], dict[str, object]]:
    """Answers from an interrupted run of the same pool, keyed by teacher and question.
    Only answers given under the whole-pool instruction and without errors are kept."""
    kept: dict[tuple[str, str], dict[str, object]] = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if "teacher_named" in row and row["output_error"] is None:
            kept[(str(row["teacher"]), str(row["question_id"]))] = row | {"reused_from": str(path)}
    return kept


def run_hosted_panel(
    key: str,
    panel: Path,
    transport: httpx.BaseTransport | None = None,
    earlier: Mapping[tuple[str, str], dict[str, object]] | None = None,
) -> Iterator[Event]:
    cap = SpendCap(TEACHER_BUDGET_USD)
    for teacher in TEACHERS:
        chat = OpenRouterChat(teacher, key, cap, transport)
        stopped: dict[str, object] | None = None
        try:
            yield from score_panel(chat, teacher.release.name, panel, earlier or {})
        except SpendCapError as reached:
            stopped = {"teacher": teacher.release.name, "reason": str(reached)}
        finally:
            chat.close()
        yield (
            "runtime",
            {
                "teacher": teacher.release.name,
                "route": teacher.route,
                "provider_pin": TEACHER_PROVIDER,
                "quantization": chat.quantization,
                "price_per_token": [chat.prompt_price, chat.completion_price],
                "served_by": sorted(f"{provider} / {model}" for provider, model in chat.served),
                "spent_usd_total": cap.spent_usd,
            },
        )
        if stopped:
            yield "stopped", stopped
            return


def score_panel(
    chat: PanelChat,
    teacher: str,
    panel: Path,
    earlier: Mapping[tuple[str, str], dict[str, object]] | None = None,
) -> Iterator[Event]:
    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    with panel.open() as source:
        for line in source:
            row = json.loads(line)
            reused = (earlier or {}).get((teacher, row["question_id"]))
            if reused is not None:
                grouped[row["tier"]].append(reused)
                yield "question", reused
                continue
            documents = row["candidates"]
            expected = frozenset(row["gold_source_ids"])
            prompt = {
                "query": row["question"],
                "candidates": [
                    {"id": item["source_id"], "evidence": item["evidence"]} for item in documents
                ],
            }
            started = perf_counter()
            output_error = None
            try:
                output = chat.complete(_INSTRUCTION, json.dumps(prompt, ensure_ascii=False), 1200)
                supplied = [item["source_id"] for item in documents]
                named, invented = allowed_teacher_ids(output, supplied)
                ranked = teacher_order(named, supplied)
            except ValueError as error:
                # One malformed answer is a measured teacher failure, not a reason to stop.
                named, ranked, invented, output_error = [], [], 0, str(error)
            observation = {
                "teacher": teacher,
                "tier": row["tier"],
                "question_id": row["question_id"],
                "category": row["category"],
                "ranked_source_ids": ranked,
                "teacher_named": len(named),
                "invalid_source_ids": invented,
                "output_error": output_error,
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
        yield "tier", {"teacher": teacher, "tier": tier, **_tier_summary(items)}


def _tier_summary(items: list[dict[str, object]]) -> dict[str, object]:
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
    return {
        "panel_questions": len(items),
        "output_errors": sum(item["output_error"] is not None for item in items),
        "intervals": summaries,
    }


def record_panel(
    events: Iterator[Event],
    directory: Path,
    payload: dict[str, object],
    publish: Callable[[str], None],
) -> None:
    rows: list[dict[str, object]] = []
    summaries: list[dict[str, object]] = []
    runtimes: list[dict[str, object]] = []
    payload["teacher_tiers"] = summaries
    payload["teacher_runtime"] = runtimes
    for kind, item in events:
        if kind == "question":
            rows.append(item)
            write_jsonl(directory / "teacher-answers.jsonl", rows)
            payload["teacher_questions_completed"] = len(rows)
        elif kind == "tier":
            summaries.append(item)
        elif kind == "stopped":
            payload["teacher_stopped"] = item
        else:
            runtimes.append(item)
        publish("teacher reference in progress")


def local_events(port: int, manifest: Path, panel: Path) -> Iterator[Event]:
    configuration = json.loads(manifest.read_text())
    path, gpu = configuration["weights"], configuration["gpu"]
    if not isinstance(path, str) or not isinstance(gpu, str):
        raise ValueError("The teacher manifest needs weights and GPU strings")
    return run_panel(port, Path(path), gpu, panel)
