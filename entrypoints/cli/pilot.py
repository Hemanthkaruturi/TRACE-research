import argparse
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ScaleOptions:
    phase: str
    output: Path
    pilot_splits: Path
    panel: Path | None
    gist_port: int | None
    teacher_port: int | None
    model_manifest: Path | None
    diagnostic_results: Path
    embedding: str
    teacher: str
    skip_full: bool
    gist_parallel: int
    baseline: Path | None = None
    paraphrases: Path | None = None
    fixes_run: Path | None = None
    review: Path | None = None
    reuse_answers: Path | None = None
    usd_per_hour: float | None = None


@dataclass(frozen=True)
class ProductOptions:
    phase: str
    output: Path
    package: str
    baseline: Path | None
    vectors: Path | None


@dataclass(frozen=True)
class ConfirmationOptions:
    """Spec 005: one domain through the five frozen systems."""

    output: Path
    phase: str
    domain: str | None
    device: str
    vectors_from: Path | None
    runs: tuple[Path, ...] = ()
    usd_per_hour: float | None = None
    wording: str = "original"


def main(
    run: Callable[[Path], int],
    scale: Callable[[ScaleOptions], int],
    product: Callable[[ProductOptions], int],
    confirmation: Callable[[ConfirmationOptions], int] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description="Run the CPU context retrieval pilot.")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--benchmark", choices=("pilot", "scale", "product", "confirmation"), default="pilot"
    )
    parser.add_argument(
        "--phase",
        choices=(
            "laptop",
            "reference",
            "teacher",
            "teacher-pools",
            "gpu-cost",
            "paraphrase",
            "fixes",
            "review",
            "standalone",
            "haystack",
            "domain",
            "report",
            "freeze",
            "g1",
            "sec-draw",
            "blind-questions",
            "label",
            "paraphrase-review",
            "h1-packet",
            "equivalence-expansions",
            "equivalence-vectors",
            "equivalence-contexts",
        ),
        default="laptop",
    )
    parser.add_argument("--pilot-splits", type=Path, default=Path("runs/pilot/splits.json"))
    parser.add_argument("--panel", type=Path)
    parser.add_argument("--usd-per-hour", type=float, help="Host price for the gpu-cost phase")
    parser.add_argument(
        "--reuse-answers", type=Path, help="Teacher answers from an interrupted run of the panel"
    )
    parser.add_argument("--gist-port", type=int)
    parser.add_argument("--teacher-port", type=int)
    parser.add_argument("--model-manifest", type=Path)
    parser.add_argument(
        "--diagnostic-results", type=Path, default=Path("runs/scale-laptop/results.json")
    )
    parser.add_argument("--embedding", choices=("granite", "qwen"), default="granite")
    parser.add_argument("--teacher", choices=("openrouter", "local"), default="openrouter")
    parser.add_argument(
        "--skip-full", action="store_true", help="Stop the reference tiers after 20M tokens"
    )
    parser.add_argument(
        "--gist-parallel", type=int, default=1, help="Concurrent requests to the gist server"
    )
    parser.add_argument(
        "--baseline", type=Path, help="RFC-0002 reference run directory to reuse tiers from"
    )
    parser.add_argument(
        "--paraphrases", type=Path, help="paraphrases.jsonl from the paraphrase phase"
    )
    parser.add_argument("--fixes-run", type=Path, help="Finished fixes run to rewrite with review")
    parser.add_argument("--review", type=Path, help="Review decisions JSONL (accept or reject)")
    parser.add_argument("--package", default="aster7_v2.1", help="Product-brief package folder")
    parser.add_argument("--domain", help="Dataset name in config/domains.py, for --phase domain")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--vectors-from", type=Path, help="Domain run whose Qwen vectors to reuse")
    parser.add_argument("--runs", type=Path, nargs="*", default=[], help="Domain runs to report")
    parser.add_argument(
        "--wording",
        choices=("original", "paraphrase", "blind-pool", "blind"),
        default="original",
        help="Question wording for --phase domain; paraphrases are the reviewed ones; "
        "blind-pool builds the blind questions' pools and keeps no ranking",
    )
    parser.add_argument(
        "--vectors", type=Path, help="RFC-0003 fixes run whose 10M bge-micro vectors to reuse"
    )
    args = parser.parse_args()
    if (args.benchmark == "confirmation") != (
        args.phase
        in {
            "domain",
            "report",
            "freeze",
            "g1",
            "sec-draw",
            "blind-questions",
            "label",
            "paraphrase-review",
            "h1-packet",
            "equivalence-expansions",
            "equivalence-vectors",
            "equivalence-contexts",
        }
    ):
        parser.error("the confirmation phases belong to --benchmark confirmation only")
    if args.phase == "domain" and (args.domain is None or confirmation is None):
        parser.error("--phase domain needs --domain")
    if args.phase == "report" and (not args.runs or args.usd_per_hour is None):
        parser.error("--phase report needs --runs and --usd-per-hour")
    product_phases = {"standalone", "haystack"}
    if (args.benchmark == "product") != (args.phase in product_phases):
        parser.error("--phase standalone and haystack belong to --benchmark product, and only them")
    if args.phase == "review" and (args.fixes_run is None or args.review is None):
        parser.error("--phase review needs --fixes-run and --review")
    if args.phase == "haystack" and args.baseline is None:
        parser.error("--phase haystack needs --baseline")
    if args.phase in {"paraphrase", "fixes"} and args.baseline is None:
        parser.error(f"--phase {args.phase} needs --baseline")
    if args.phase == "fixes" and args.paraphrases is None:
        parser.error("--phase fixes needs --paraphrases")
    if args.gist_parallel < 1:
        parser.error("--gist-parallel must be at least 1")
    directory: Path = args.output
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    try:
        if args.benchmark == "confirmation" and confirmation is not None:
            return confirmation(
                ConfirmationOptions(
                    directory,
                    args.phase,
                    args.domain,
                    args.device,
                    args.vectors_from,
                    tuple(args.runs),
                    args.usd_per_hour,
                    args.wording,
                )
            )
        if args.benchmark == "product":
            return product(
                ProductOptions(args.phase, directory, args.package, args.baseline, args.vectors)
            )
        if args.benchmark == "scale":
            return scale(
                ScaleOptions(
                    args.phase,
                    directory,
                    args.pilot_splits,
                    args.panel,
                    args.gist_port,
                    args.teacher_port,
                    args.model_manifest,
                    args.diagnostic_results,
                    args.embedding,
                    args.teacher,
                    args.skip_full,
                    args.gist_parallel,
                    args.baseline,
                    args.paraphrases,
                    args.fixes_run,
                    args.review,
                    args.reuse_answers,
                    args.usd_per_hour,
                )
            )
        return run(directory)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Pilot failed: {type(error).__name__}: {error}\n")
