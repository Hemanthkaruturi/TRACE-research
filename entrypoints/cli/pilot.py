import argparse
import logging
from collections.abc import Callable
from pathlib import Path


def main(run: Callable[[Path], int]) -> int:
    parser = argparse.ArgumentParser(description="Run the CPU context retrieval pilot.")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    directory: Path = args.output
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    try:
        return run(directory)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Pilot failed: {error}\n")
