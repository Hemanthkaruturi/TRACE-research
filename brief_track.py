"""Wiring for the product-brief track (spec 004): package, corpus mode, run and report."""

import platform
from pathlib import Path

from threadpoolctl import threadpool_limits

from config.sources import ONYX, PACKAGES, SEED
from connectors.corpus.annotation_runner import CACHE
from connectors.corpus.baseline import read_baseline
from connectors.corpus.product_package import read_package
from connectors.corpus.releases import fetch
from connectors.results.environment import run_environment
from connectors.results.product_report import product_report
from connectors.results.scale_report import ScaleRun, write_text
from connectors.search.product_runner import THREADS, haystack, product_cpu, standalone
from connectors.search.product_track import Mode
from connectors.search.scale_models import GLiNER
from core.retrieval.corpus import Offsets
from entrypoints.cli.pilot import ProductOptions

ROOT = Path(__file__).parent


def run_product(options: ProductOptions, git_commit: str | None) -> int:
    if not git_commit:
        raise ValueError("A local Git commit is required for scored benchmark runs")
    entry = PACKAGES.get(options.package)
    if entry is None:
        raise ValueError(f"Unknown package {options.package}; registered: {sorted(PACKAGES)}")
    if options.phase == "haystack" and entry is PACKAGES["aster7"]:
        raise ValueError("Only Aster 7 v2 runs in haystack mode; v1 is a standalone check")
    package = read_package(ROOT, entry)
    options.output.mkdir(parents=True, exist_ok=False)
    stages: dict[str, dict[str, object]] = {}
    run = ScaleRun(
        {
            "phase": f"product {options.phase}",
            "git_commit": git_commit,
            "hardware": platform.platform(),
            "environment": run_environment(),
            "seed": SEED,
            "stages": stages,
        },
        stages,
        options.output,
    )
    if options.phase == "haystack":
        if options.baseline is None:
            raise ValueError("The haystack phase needs --baseline")
        baseline = read_baseline(options.baseline)
        documents = fetch(ONYX, ONYX.assets[1], CACHE)
        run.payload["baseline_run"] = {
            "directory": str(baseline.directory),
            "commit": baseline.commit,
        }
        run.payload["reused_vectors"] = str(options.vectors) if options.vectors else None

        def make_mode(offsets: Offsets, fields: GLiNER) -> Mode:
            return haystack(package, baseline, documents, offsets, fields, options.vectors)
    else:

        def make_mode(offsets: Offsets, fields: GLiNER) -> Mode:
            return standalone(package, offsets, fields)

    with threadpool_limits(limits=THREADS):
        product_cpu(options.output, CACHE, package, make_mode, run.payload, run.publish)
    run.stage("Product-brief retrieval", "measured", f"{options.phase} on {entry.name}")
    run.publish(f"product {options.phase} measured")
    # Publishing writes the generic run summary; the product report replaces it.
    write_text(options.output / "report.md", product_report(run.payload))
    return 0
