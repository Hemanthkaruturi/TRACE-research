"""Root wiring for the scale follow-up phases that build on a finished baseline run."""

from pathlib import Path

from threadpoolctl import threadpool_limits

from config.scale_sources import QWEN_EMBED
from config.sources import ENCODER, ONYX
from connectors.corpus.annotation_runner import CACHE
from connectors.corpus.baseline import Baseline, read_baseline, read_paraphrases, tier_units
from connectors.corpus.releases import fetch, questions
from connectors.results.scale_report import ScaleRun
from connectors.search.fixes_reference import fixes_cpu
from connectors.search.gpu_cost import time_indexing
from connectors.search.teacher_pools import teacher_pools
from core.retrieval.scale import Cohort, partition, without_sources
from entrypoints.cli.pilot import ScaleOptions


def _baseline_cohort(directory: Path) -> tuple[Baseline, Cohort]:
    """The baseline run's cohort, without the questions it excluded for ambiguous evidence."""
    baseline = read_baseline(directory)
    cohort = partition(questions(fetch(ONYX, ONYX.assets[0], CACHE)), baseline.exposed)
    return baseline, Cohort(
        without_sources(cohort.exposed, baseline.ambiguous),
        without_sources(cohort.holdout, baseline.ambiguous),
    )


def run_teacher_pools(run: ScaleRun, options: ScaleOptions) -> None:
    if options.baseline is None:
        raise ValueError("The teacher-pools phase needs --baseline")
    baseline, cohort = _baseline_cohort(options.baseline)
    run.payload["baseline_run"] = {"directory": str(baseline.directory), "commit": baseline.commit}
    run.payload["teacher_pool_rows"] = teacher_pools(
        baseline,
        fetch(ONYX, ONYX.assets[1], CACHE),
        cohort.holdout,
        fetch(ENCODER, ENCODER.assets[0], CACHE),
        options.output / "teacher-pools.jsonl",
    )


def run_fixes(run: ScaleRun, options: ScaleOptions) -> None:
    if options.baseline is None or options.paraphrases is None:
        raise ValueError("The fixes phase needs --baseline and --paraphrases")
    baseline, cohort = _baseline_cohort(options.baseline)
    paraphrased, counts = read_paraphrases(options.paraphrases, cohort.holdout)
    run.payload["baseline_run"] = {"directory": str(baseline.directory), "commit": baseline.commit}
    run.payload["paraphrased_questions"] = counts | {"source": str(options.paraphrases)}
    with threadpool_limits(limits=16):
        fixes_cpu(
            options.output,
            CACHE,
            fetch(ONYX, ONYX.assets[1], CACHE),
            baseline,
            cohort,
            paraphrased,
            run.payload,
            run.publish,
        )


def run_gpu_cost(run: ScaleRun, options: ScaleOptions) -> None:
    """Qwen3-0.6B indexing time on CUDA for the int8 file the CPU runs used and the full
    file, over the baseline's 10M units (spec 004 T011)."""
    if options.baseline is None or options.usd_per_hour is None:
        raise ValueError("The gpu-cost phase needs --baseline and --usd-per-hour")
    baseline = read_baseline(options.baseline)
    units = tier_units(
        baseline,
        fetch(ONYX, ONYX.assets[1], CACHE),
        fetch(ENCODER, ENCODER.assets[0], CACHE),
        "10M",
    )
    tokenizer = fetch(QWEN_EMBED, "tokenizer.json", CACHE)
    full = fetch(QWEN_EMBED, "onnx/model.onnx", CACHE)
    fetch(QWEN_EMBED, "onnx/model.onnx_data", CACHE)  # read by ONNX Runtime from full's folder
    quantized = fetch(QWEN_EMBED, QWEN_EMBED.assets[1], CACHE)
    run.payload["gpu_indexing"] = [
        time_indexing(units, weights, tokenizer, options.usd_per_hour)
        for weights in (quantized, full)
    ]
