"""Grading sessions (RFC-0006 row 25): each task is a fresh headless Claude Code session on
Claude Opus 5.5, with no tools and no MCP servers by its command flags, started in an empty
folder outside the repo and not saved. The session's own record of its tools, MCP servers,
model and folder is checked and saved with the prompt and raw output; the model's word is
never relied on."""

import json
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from config.confirmation import GRADER_MODEL

# The flags are the isolation: no built-in tools, only the (empty) MCP list given here, no
# saved session. stream-json carries the session's init record.
FLAGS = (
    "-p",
    "--model",
    GRADER_MODEL,
    "--tools",
    "",
    "--strict-mcp-config",
    "--mcp-config",
    '{"mcpServers":{}}',
    "--no-session-persistence",
    "--output-format",
    "stream-json",
    "--verbose",
)
REPO = Path(__file__).resolve().parents[2]
# Waits after a usage-limit refusal (overnight brief §3): 5, 10, then 20 minutes, then give up.
LIMIT_WAITS = (300, 600, 1200)
Runner = Callable[[list[str], str, Path], str]


@dataclass(frozen=True)
class Session:
    name: str
    text: str
    record: Path


def _run(command: list[str], prompt: str, folder: Path) -> str:
    done = subprocess.run(  # noqa: S603 -- fixed flags; the prompt goes on stdin, not the command
        command, input=prompt, cwd=folder, capture_output=True, text=True, check=False, timeout=3600
    )
    if done.returncode and not _limited(done.stdout + done.stderr):
        raise subprocess.CalledProcessError(done.returncode, command, done.stdout, done.stderr)
    return done.stdout + ("\n" + json.dumps({"stderr": done.stderr}) if done.returncode else "")


def _limited(text: str) -> bool:
    """A refusal for the plan's usage limit, which passes with time, not a failed session."""
    lowered = text.lower()
    return "limit" in lowered and any(w in lowered for w in ("usage", "reached", "hit your"))


def _checked(init: dict[str, object], folder: Path) -> None:
    """Refuse a session whose own record shows anything beyond the empty sandbox."""
    problems = []
    if init.get("tools"):
        problems.append(f"tools {init['tools']}")
    if init.get("mcp_servers"):
        problems.append(f"MCP servers {init['mcp_servers']}")
    if init.get("additional_directories"):
        problems.append(f"extra directories {init['additional_directories']}")
    if init.get("model") != GRADER_MODEL:
        problems.append(f"model {init.get('model')}")
    cwd = Path(str(init.get("cwd", ""))).resolve()
    if cwd != folder.resolve() or REPO in (cwd, *cwd.parents):
        problems.append(f"working folder {cwd}")
    if problems:
        raise RuntimeError("Grading session not isolated: " + "; ".join(problems))


def grade(
    prompt: str,
    name: str,
    records: Path,
    runner: Runner = _run,
    sleep: Callable[[float], None] = time.sleep,
) -> Session:
    """One fresh session: prompt in, final text out; the record holds everything else."""
    claude = shutil.which("claude")
    if claude is None:
        raise RuntimeError("Claude Code (claude) is not installed")
    command = [claude, *FLAGS]
    for wait in (*LIMIT_WAITS, None):
        started = datetime.now(UTC).isoformat()
        with tempfile.TemporaryDirectory(prefix="grading-") as empty:
            folder = Path(empty)
            raw = runner(command, prompt, folder)
            events = [json.loads(line) for line in raw.splitlines() if line.strip()]
            init = next(
                (e for e in events if e.get("type") == "system" and e.get("subtype") == "init"),
                None,
            )
            if init is not None:
                _checked(init, folder)
        found: dict[str, object] = next((e for e in events if e.get("type") == "result"), {})
        if not (found.get("is_error") or init is None) or not _limited(raw):
            break
        if wait is None:
            raise RuntimeError(f"Grading session {name}: usage limit still reached after 35 min")
        sleep(wait)
    if init is None:
        raise RuntimeError(f"Grading session {name} gave no init record")
    result = next(e for e in events if e.get("type") == "result")
    if result.get("is_error"):
        raise RuntimeError(f"Grading session {name} failed: {result.get('result')}")
    path = records / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "name": name,
                "started": started,
                "model": init.get("model"),
                "claude_code_version": init.get("claude_code_version"),
                "command": [Path(command[0]).name, *FLAGS],
                "tools": init.get("tools"),
                "mcp_servers": init.get("mcp_servers"),
                "prompt": prompt,
                "output": result.get("result"),
                "usage": result.get("usage"),
                "events": events,
            },
            indent=1,
            ensure_ascii=False,
        )
        + "\n"
    )
    return Session(name, str(result.get("result") or ""), path)


def json_answer(text: str) -> object:
    """The JSON a grader was asked for: the whole reply, or its one fenced block."""
    body = text.strip()
    if body.startswith("```"):
        body = body.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(body)
