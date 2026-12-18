"""What a run's commit alone does not pin down, recorded with every run."""

import hashlib
import os
import platform
import shutil
import subprocess
from collections.abc import Mapping
from importlib.metadata import distributions
from pathlib import Path


def run_environment() -> dict[str, object]:
    """The interpreter, every installed package, the lockfile hash and the tracked files that
    differ from the commit: a dependency swapped on one host shows up here."""
    git = shutil.which("git")
    if git is None:
        raise ValueError("git is needed to record which tracked files differ from the commit")
    changed = subprocess.run(  # noqa: S603 -- fixed arguments, no user input
        [git, "status", "--porcelain", "--untracked-files=no"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return {
        "python": platform.python_version(),
        "uv_lock_sha256": hashlib.sha256(Path("uv.lock").read_bytes()).hexdigest(),
        "uncommitted": [line.strip() for line in changed],
        # The CUDA libraries an onnxruntime-gpu session loads come from this path.
        "ld_library_path": os.environ.get("LD_LIBRARY_PATH", ""),
        "packages": dict(
            sorted((item.metadata["Name"].lower(), item.version) for item in distributions())
        ),
    }


def environment_line(payload: Mapping[str, object]) -> str:
    """One report line that flags a run whose code or packages differ from its commit."""
    environment = payload.get("environment")
    if not isinstance(environment, dict):
        return "Environment: not recorded by this run's code."
    packages = environment["packages"]
    runtime = ", ".join(
        f"{name} {packages[name]}" for name in sorted(packages) if name.startswith("onnxruntime")
    )
    changed = environment["uncommitted"]
    state = (
        f"**uncommitted changes to {', '.join(item.split()[-1] for item in changed)}**"
        if changed
        else "no uncommitted changes"
    )
    return (
        f"Environment: Python {environment['python']}, {runtime}, {state}; "
        "the full package list is in results.json."
    )
