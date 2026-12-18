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


def main(run: Callable[[Path], int], scale: Callable[[ScaleOptions], int]) -> int:
    parser = argparse.ArgumentParser(description="Run the CPU context retrieval pilot.")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--benchmark", choices=("pilot", "scale"), default="pilot")
    parser.add_argument(
        "--phase",
        choices=("laptop", "reference", "teacher", "paraphrase", "fixes"),
        default="laptop",
    )
    parser.add_argument("--pilot-splits", type=Path, default=Path("runs/pilot/splits.json"))
    parser.add_argument("--panel", type=Path)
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
    args = parser.parse_args()
    if args.phase in {"paraphrase", "fixes"} and args.baseline is None:
        parser.error(f"--phase {args.phase} needs --baseline")
    if args.phase == "fixes" and args.paraphrases is None:
        parser.error("--phase fixes needs --paraphrases")
    if args.gist_parallel < 1:
        parser.error("--gist-parallel must be at least 1")
    directory: Path = args.output
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    try:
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
                )
            )
        return run(directory)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Pilot failed: {type(error).__name__}: {error}\n")
