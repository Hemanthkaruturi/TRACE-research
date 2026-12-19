"""The freeze check (spec 005 FR-12): after G0, a run whose settings, question files or code
differ from the frozen run spec is refused, except files a recorded crash fix changed."""

import json
import shutil
import subprocess
from collections.abc import Iterable, Mapping
from hashlib import sha256
from pathlib import Path
from typing import Any

import config.confirmation as frozen_settings
from core.retrieval.domain_scoring import DomainQuestion

FROZEN = Path("config/frozen.json")
QUESTIONS = Path("config/questions")
# Code that decides a result; reports and docs may change after the freeze.
CODE = ("core", "connectors/corpus", "connectors/search", "config", "confirmation_track.py")


def settings() -> dict[str, object]:
    """The frozen settings as JSON values, by name."""
    return {
        name: json.loads(json.dumps(value))
        for name, value in vars(frozen_settings).items()
        if name.isupper()
    }


def file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def refusals(
    frozen: Mapping[str, Any],
    current: Mapping[str, object],
    question_hashes: Mapping[str, str],
    changed_code: Iterable[str],
) -> list[str]:
    """Why a run may not start; empty when it may."""
    reasons = []
    pinned = frozen["settings"]
    for name in sorted(set(pinned) | set(current)):
        if pinned.get(name) != current.get(name):
            reasons.append(f"setting {name} is {current.get(name)!r}, frozen {pinned.get(name)!r}")
    files = frozen["question_files"]
    for path, digest in sorted(files.items()):
        if question_hashes.get(path) != digest:
            reasons.append(f"question file {path} changed")
    fixes = frozen.get("crash_fixes", [])
    allowed = {path for fix in fixes for path in fix["files"]}
    reasons += [
        f"code file {path} changed after the freeze" for path in sorted(set(changed_code) - allowed)
    ]
    return reasons


def changed_since(commit: str) -> list[str]:
    git = shutil.which("git")
    if git is None:
        raise OSError("git is needed to check the freeze")
    # The freeze's own records are written after the frozen commit; they are not code.
    records = (f":(exclude){FROZEN}", f":(exclude){QUESTIONS}")
    out = subprocess.run(  # noqa: S603 -- fixed arguments; the commit comes from frozen.json
        [git, "diff", "--name-only", commit, "--", *CODE, *records],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [line for line in out.splitlines() if line]


def question_lines(questions: Iterable[DomainQuestion]) -> str:
    """A question sample as the freeze stores it: one JSON line per question, in run order."""
    return "".join(
        json.dumps(
            {
                "id": q.id,
                "text": q.text,
                "gold": [[g.document, g.start, g.end] for g in q.gold],
                "own_document": q.own_document,
            },
            ensure_ascii=False,
        )
        + "\n"
        for q in questions
    )


def slug(domain: str) -> str:
    """A domain's name as a file name: "BeIR/nq" is beir-nq, as on question and alias sheets."""
    return "".join(c if c.isalnum() else "-" for c in domain.lower()).strip("-")


def question_file(domain: str, wording: str) -> Path:
    return QUESTIONS / f"{slug(domain)}--{wording}.jsonl"


def write_freeze(
    commit: str, samples: Mapping[tuple[str, str], str], pending: Iterable[str]
) -> Path:
    """Write each domain's question sample and the run spec that pins them (G0)."""
    QUESTIONS.mkdir(parents=True, exist_ok=True)
    files = {}
    for (domain, wording), lines in sorted(samples.items()):
        path = question_file(domain, wording)
        path.write_text(lines)
        files[str(path)] = file_hash(path)
    record = {
        "commit": commit,
        "settings": settings(),
        "question_files": files,
        "pending": sorted(pending),
        "amendments": list(frozen_settings.AMENDMENTS),
        "crash_fixes": [],
    }
    FROZEN.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    return FROZEN


def check_questions(domain: str, wording: str, questions: Iterable[DomainQuestion]) -> None:
    """Refuse a run whose loaded questions differ from the frozen sample (FR-12)."""
    path = question_file(domain, wording)
    if not path.is_file():
        raise ValueError(f"Run refused by the freeze: {domain} ({wording}) has no frozen sample")
    if path.read_text() != question_lines(questions):
        raise ValueError(f"Run refused by the freeze: {domain} ({wording}) questions changed")


def check_freeze(path: Path = FROZEN) -> None:
    """Refuse the run with every reason, or return when it matches the freeze."""
    frozen = json.loads(path.read_text())
    files = frozen["question_files"]
    hashes = {name: file_hash(Path(name)) for name in files if Path(name).is_file()}
    reasons = refusals(frozen, settings(), hashes, changed_since(frozen["commit"]))
    if reasons:
        raise ValueError("Run refused by the freeze (spec 005 FR-12): " + "; ".join(reasons))
