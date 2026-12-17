import platform
import resource
from dataclasses import dataclass
from pathlib import Path

from config.sources import ONYX, SEED
from connectors.corpus.releases import fetch, license_record, questions, rows
from connectors.results.scale_report import publish, read_pilot_split, write_json, write_jsonl
from core.retrieval.corpus import Question
from core.retrieval.scale import Cohort, cohort_summary, partition, teacher_panel
from entrypoints.cli.pilot import ScaleOptions

CACHE = Path(".pilot-cache")


@dataclass
class ScaleRun:
    payload: dict[str, object]
    stages: dict[str, dict[str, object]]
    directory: Path

    def stage(self, name: str, status: str, detail: str) -> None:
        self.stages[name] = {"status": status, "detail": detail}

    def publish(self, status: str) -> None:
        self.payload["status"] = status
        self.payload["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        publish(self.directory, self.payload)


def _cohorts(run: ScaleRun, pilot_splits: Path, q_rows: list[Question], doc_path: Path) -> Cohort:
    cohort = partition(q_rows, read_pilot_split(pilot_splits))
    if (len(cohort.exposed), len(cohort.holdout)) != (100, 400):
        raise ValueError("The pinned scale benchmark expects 100 exposed and 400 unseen questions")
    remaining = set().union(*(question.gold for question in q_rows))
    mapped: set[str] = set()
    for row in rows(doc_path, ["doc_id"]):
        doc_id = row["doc_id"]
        if isinstance(doc_id, str) and doc_id in remaining:
            mapped.add(doc_id)
            remaining.remove(doc_id)
        if not remaining:
            break
    run.payload["cohorts"] = {
        label: cohort_summary(group, frozenset(mapped))
        for label, group in (("original sample", cohort.exposed), ("fresh holdout", cohort.holdout))
    }
    panel = teacher_panel(cohort.holdout, SEED + 4, 40)
    write_json(
        run.directory / "splits.json",
        {
            "dataset": ONYX.name,
            "revision": ONYX.revision,
            "exposed": [question.id for question in cohort.exposed],
            "holdout": [question.id for question in cohort.holdout],
            "teacher_panel": [question.id for question in panel],
            "unresolved_document_ids": sorted(remaining),
        },
    )
    run.stage(
        "Question audit", "measured", "Matched pinned questions to the original split and corpus."
    )
    return cohort


def run_scale(options: ScaleOptions, git_commit: str | None) -> int:
    if not git_commit:
        raise ValueError("A local Git commit is required for scored benchmark runs")
    options.output.mkdir(parents=True, exist_ok=False)
    stages: dict[str, dict[str, object]] = {}
    run = ScaleRun(
        {
            "phase": options.phase,
            "git_commit": git_commit,
            "hardware": platform.platform(),
            "seed": SEED,
            "stages": stages,
        },
        stages,
        options.output,
    )
    run.stage("Reference retrieval", "pending", "Requires the supplied reference CPU host.")
    run.stage(
        "Offline teacher", "pending", "Requires a benchmark candidate panel and supplied GPU."
    )
    try:
        run.payload["licenses"] = [license_record(ONYX, CACHE)]
        question_path = fetch(ONYX, ONYX.assets[0], CACHE)
        document_path = fetch(ONYX, ONYX.assets[1], CACHE)
        _cohorts(run, options.pilot_splits, questions(question_path), document_path)
        write_jsonl(run.directory / "citations.jsonl", [])
        run.publish("diagnostics pending")
    except (KeyError, OSError, ValueError) as error:
        run.stage("Inputs", "failed", str(error))
        run.publish("failed")
        raise
    return 0
