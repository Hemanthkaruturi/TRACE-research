"""Secrets read from the environment or the git-ignored .env file; never logged or stored."""

import os
from pathlib import Path


def env_value(name: str, env_file: Path = Path(".env")) -> str:
    value = os.environ.get(name, "")
    if not value and env_file.is_file():
        for line in env_file.read_text().splitlines():
            key, _, found = line.partition("=")
            if key.strip() == name:
                value = found.strip().strip("\"'")
    if not value:
        raise ValueError(f"{name} is not set in the environment or .env")
    return value
