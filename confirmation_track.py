"""Wiring for the cross-domain confirmation (spec 005): load one domain, run the five frozen
systems, and write the run record."""

import json
import platform
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from typing import Any

from threadpoolctl import threadpool_limits
from tokenizers import Tokenizer

from config.confirmation import SEED
from config.domains import LEGALBENCH_SOURCES, DomainSource
from config.scale_sources import QWEN_EMBED
from config.sources import ENCODER
from connectors.corpus.annotation_runner import CACHE
from connectors.corpus.company_domains import ASTER, ERB, aster, enterprise
from connectors.corpus.domain_sources import Domain, beir, cleared, legalbench_archive
from connectors.corpus.releases import fetch
from connectors.corpus.wikinews import NAME as WIKINEWS
from connectors.corpus.wikinews import wikinews
from connectors.results.confirmation_report import confirmation_report
from connectors.results.environment import run_environment
from connectors.results.freeze import FROZEN, check_freeze
from connectors.search.domain_runner import run_domain
from connectors.search.product_runner import THREADS
from connectors.search.scale_models import ScaleEncoder
from entrypoints.cli.pilot import ConfirmationOptions

# The frozen default indexes with full precision (RFC-0006 §3 row 19); the GPU batches more.
GPU_BATCH = 64
ERB_TIERS = {"EnterpriseRAG-Bench 10M": "10M", "EnterpriseRAG-Bench 20M": "20M"}
# Full precision for documents and queries (RFC-0006 §3 row 19; int8 was slower on the c3).
WEIGHTS = "onnx/model.onnx"


def _domain(name: str, wording: str) -> tuple[Domain, list[DomainSource]]:
    """The domain and its register entries; each loader refuses before download unless the
    entry is cleared (FR-13). Only the company domains have reviewed paraphrases yet."""
    if name in ERB_TIERS:
        return enterprise(ERB_TIERS[name], CACHE, wording), [cleared(ERB)]
    if name == ASTER:
        return aster(Path(), wording), [cleared(ASTER)]
    if wording != "original":
        raise ValueError(f"{name} has no reviewed paraphrases yet; they come with T015")
    if name.startswith("BeIR/"):
        return beir(name, CACHE), [cleared(name)]
    if name == "LegalBench-RAG":
        return legalbench_archive(CACHE), [cleared(source) for source in LEGALBENCH_SOURCES]
    if name == WIKINEWS:
        return wikinews(CACHE), [cleared(name)]
    raise ValueError(f"No loader for {name} yet")


def _with_index_costs(run: dict[str, Any]) -> dict[str, Any]:
    """A run that reused another host's vectors is costed by the run that embedded them."""
    if not run.get("vectors_from"):
        return run
    indexing = json.loads((Path(run["vectors_from"]).parent / "results.json").read_text())
    return run | {"index_costs": indexing.get("index_costs"), "index_device": indexing["device"]}


def write_report(options: ConfirmationOptions) -> int:
    """The report over finished domain runs (spec 005 FR-11)."""
    runs = [
        _with_index_costs(json.loads((run / "results.json").read_text())) for run in options.runs
    ]
    options.output.mkdir(parents=True, exist_ok=True)
    report = confirmation_report(runs, options.usd_per_hour or 0.0)
    (options.output / "report.md").write_text(report)
    return 0


def run_confirmation(options: ConfirmationOptions, git_commit: str | None) -> int:
    if options.phase == "report":
        return write_report(options)
    if not git_commit:
        raise ValueError("A local Git commit is required for scored benchmark runs")
    if options.domain is None:
        raise ValueError("The domain phase needs --domain")
    frozen = FROZEN.is_file()
    if frozen:
        check_freeze()
    options.output.mkdir(parents=True, exist_ok=False)
    raw = Tokenizer.from_file(str(fetch(ENCODER, ENCODER.assets[0], CACHE)))
    raw.no_padding()
    raw.no_truncation()

    def offsets(text: str) -> list[tuple[int, int]]:
        spans: list[tuple[int, int]] = raw.encode(text, add_special_tokens=False).offsets
        return spans

    weights = fetch(QWEN_EMBED, WEIGHTS, CACHE)
    fetch(QWEN_EMBED, "onnx/model.onnx_data", CACHE)  # read by ONNX Runtime from weights' folder
    batch = GPU_BATCH if options.device == "cuda" else 16
    encoder = ScaleEncoder(
        weights,
        fetch(QWEN_EMBED, "tokenizer.json", CACHE),
        THREADS,
        "last",
        batch=batch,
        device=options.device,
    )
    begin = perf_counter()
    domain, entries = _domain(options.domain, options.wording)
    if not domain.questions:
        # Wikinews has blind questions only; they arrive with T015.
        raise ValueError(f"{options.domain} has no questions yet")
    with threadpool_limits(limits=THREADS):
        result = run_domain(
            domain, encoder, offsets, options.output / "domain", options.vectors_from
        )
    payload = {
        "phase": "confirmation domain",
        # Before G0 there is no freeze; such runs are dry runs, not results (spec 005 FR-12).
        "frozen": frozen,
        "wording": options.wording,
        "git_commit": git_commit,
        "hardware": platform.platform(),
        "device": options.device,
        "environment": run_environment(),
        "seed": SEED,
        "register": [asdict(entry) for entry in entries],
        "weights": f"{QWEN_EMBED.name}@{QWEN_EMBED.revision}/{WEIGHTS}",
        "vectors_from": str(options.vectors_from) if options.vectors_from else None,
        "wall_seconds": perf_counter() - begin,
        **result,
    }
    (options.output / "results.json").write_text(json.dumps(payload, indent=1))
    return 0
