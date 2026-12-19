from dataclasses import dataclass
from pathlib import Path

from config.scale_sources import TEACHER
from config.secrets import env_value
from config.sources import Release

OPENROUTER_URL = "https://openrouter.ai/api/v1"
TEACHER_BUDGET_USD = 10.0
# One provider and precision for every teacher, so differences come from the models.
TEACHER_PROVIDER = "deepinfra/fp8"


@dataclass(frozen=True)
class HostedTeacher:
    release: Release
    route: str


# Largest first: if the cap stops the stage, the strongest reference is already measured.
TEACHERS = (
    HostedTeacher(
        Release(
            "deepseek-ai/DeepSeek-V4-Pro",
            "b5968e9190ef611bbf34a7229255be88a0e937c1",
            "MIT",
            "model",
            (),
        ),
        "deepseek/deepseek-v4-pro",
    ),
    HostedTeacher(
        Release(
            "Qwen/Qwen3.5-397B-A17B",
            "8472618112abcbd45acbcdc58436aff4233c23f7",
            "Apache-2.0",
            "model",
            (),
        ),
        "qwen/qwen3.5-397b-a17b",
    ),
    HostedTeacher(
        Release(
            "deepseek-ai/DeepSeek-V4-Flash",
            "60d8d70770c6776ff598c94bb586a859a38244f1",
            "MIT",
            "model",
            (),
        ),
        "deepseek/deepseek-v4-flash",
    ),
    HostedTeacher(TEACHER, "qwen/qwen3.5-35b-a3b"),
)


def openrouter_key(env_file: Path = Path(".env")) -> str:
    return env_value("OPENROUTER_API_KEY", env_file)
