import json
import logging
import platform
import re
from pathlib import Path
from typing import Literal, cast

import httpx
from threadpoolctl import threadpool_limits
from tokenizers import Tokenizer

from config.scale_sources import (
    GIST,
    GLINER,
    GRANITE,
    LAPTOP_DIAGNOSTIC_TOKENS,
    LAPTOP_PROFILE_QUERIES,
    QWEN_EMBED,
    TEACHER,
    TEACHER_GGUF,
)
from config.sources import CPU_THREADS, ENCODER, ONYX, ORG, RERANKER, SEED, Release
from connectors.corpus.raw_files import raw_fixtures
from connectors.corpus.releases import (
    documents,
    fetch,
    license_record,
    org_annotations,
    questions,
    rows,
)
from connectors.corpus.scale_inputs import scale_license
from connectors.llm.local import LocalChat
from connectors.llm.teacher_run import record_panel
from connectors.results.scale_report import ScaleRun, read_pilot_split, write_json, write_jsonl
from connectors.search.lexical import Lexical
from connectors.search.reference_runner import reference_cpu
from connectors.search.scale_diagnostics import encoder_screen, profile_bench
from connectors.search.scale_models import GLiNER, ScaleEncoder
from core.retrieval.annotations import (
    alias_labels,
    alias_scores,
    date_scores,
    orgforge_questions,
    parse_dates,
)
from core.retrieval.corpus import Question, make_tiers, select_pool, unitize
from core.retrieval.scale import Cohort, cohort_summary, interval, partition, teacher_panel
from entrypoints.cli.pilot import ScaleOptions

CACHE = Path(".pilot-cache")
LOG = logging.getLogger(__name__)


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


def _register(run: ScaleRun, release: Release) -> None:
    licenses = cast("list[dict[str, str]]", run.payload.setdefault("licenses", []))
    licenses.append(scale_license(release, CACHE))


def _annotations(run: ScaleRun) -> None:
    _register(run, ORG)
    org_path = fetch(ORG, ORG.assets[0], CACHE)
    annotations = org_annotations(org_path, SEED)
    dates = date_scores(annotations)
    kinds = raw_fixtures(run.directory / "raw-fixtures")
    if not all(entry["span_resolves"] for entry in kinds):
        raise ValueError("Raw input fixture did not resolve its annotated span")
    write_jsonl(run.directory / "citations.jsonl", kinds)
    aliases = alias_labels()
    run.payload["annotations"] = {
        "date_scores": dates,
        "parsers": kinds,
        "paired_date_match_delta": interval(
            {
                str(index): float(date in parse_dates(body))
                for index, (body, date, _) in enumerate(annotations)
                if date
            },
            SEED,
            paired={
                str(index): float(date in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", body))
                for index, (body, date, _) in enumerate(annotations)
                if date
            },
        ),
        "alias_normalized": alias_scores(aliases, acronym=False),
        "alias_with_acronyms": alias_scores(aliases, acronym=True),
    }
    run.stage(
        "Raw parsing and dates",
        "measured",
        (
            f"{len(kinds)} text-bearing format fixtures resolved their gold spans. On "
            f"{dates['metadata_labeled']} OrgForge records, the timestamp-aware parser matched "
            f"{dates['metadata_matches_timestamp_aware']} metadata dates, up from "
            f"{dates['metadata_matches_original']}; {dates['literal_metadata_date_present']} "
            "annotated dates occurred literally in the body."
        ),
    )
    run.stage(
        "Alias diagnostic",
        "measured",
        (
            f"{len(aliases)} controlled labeled pairs include acronym collisions and nicknames. "
            "The fixture limits what can be concluded about natural alias resolution."
        ),
    )

    events = []
    for row in rows(org_path, ["doc_id", "title", "body", "day", "actors", "doc_type"]):
        actors = json.loads(str(row["actors"] or "[]"))
        row["actors"] = actors if isinstance(actors, list) else []
        events.append(row)
    generated, sources = orgforge_questions(events, SEED, 320)
    if len(generated) < 300:
        raise ValueError(f"Only {len(generated)} eligible OrgForge questions could be generated")
    write_jsonl(
        run.directory / "orgforge-questions.jsonl",
        [
            {
                "question_id": q.id,
                "question": q.text,
                "labels": [
                    {"source_id": key, "version": sources[key].version} for key in sorted(q.gold)
                ],
            }
            for q in generated
        ],
    )
    run.stage(
        "OrgForge question generation",
        "measured",
        (
            f"Generated {len(generated)} questions with mapped evidence "
            f"from {len(sources)} sources. "
            "The generator uses structured events from the pinned release. This diagnostic set "
            "is distinct from the 60-day simulation and the publisher's question set."
        ),
    )
    try:
        _register(run, GLINER)
        model = GLiNER(
            fetch(GLINER, GLINER.assets[1], CACHE),
            fetch(GLINER, GLINER.assets[0], CACHE),
            CPU_THREADS,
        )
        true = predicted = labeled = visible = dates_found = dates_labeled = 0
        for text, annotated, actors in annotations[:60]:
            extracted = model.extract(text, ("person", "date"))
            persons = {entity.text.casefold() for entity in extracted if entity.label == "person"}
            extracted_dates = set().union(
                *(parse_dates(entity.text) for entity in extracted if entity.label == "date")
            )
            dates_labeled += bool(annotated)
            dates_found += bool(annotated) and annotated in extracted_dates
            gold = {actor.casefold() for actor in actors}
            true += len(persons & gold)
            predicted += len(persons)
            labeled += len(gold)
            visible += sum(actor in text.casefold() for actor in gold)
        run.payload["gliner"] = {
            "documents": 60,
            "person_matches": true,
            "person_predictions": predicted,
            "metadata_names": labeled,
            "names_visible_in_full_body": visible,
            "metadata_precision": true / max(1, predicted),
            "metadata_recall": true / max(1, labeled),
            "max_words_per_body": 220,
            "date_metadata_matches": dates_found,
            "date_metadata_labeled": dates_labeled,
        }
        run.stage(
            "GLiNER2",
            "measured",
            (
                f"{true} matches to {labeled} actor-metadata labels among 60 inputs, "
                f"with {predicted} predicted names. Metadata match is a proxy for field quality."
            ),
        )
    except (OSError, ValueError, KeyError, httpx.HTTPError) as error:
        run.stage("GLiNER2", "blocked", str(error))


def _laptop(run: ScaleRun, cohort: Cohort, doc_path: Path, options: ScaleOptions) -> None:
    _annotations(run)
    run.publish("laptop in progress")
    _register(run, ENCODER)
    tokenizer = Tokenizer.from_file(str(fetch(ENCODER, ENCODER.assets[0], CACHE)))
    tokenizer.no_padding()
    tokenizer.no_truncation()
    required = frozenset(key for question in cohort.exposed for key in question.gold)
    pool, missing = select_pool(documents(doc_path), required, SEED, 10_000)
    if missing:
        raise ValueError("Exposed development evidence was unavailable")
    tier, tokens = make_tiers(
        pool,
        required,
        [LAPTOP_DIAGNOSTIC_TOKENS],
        lambda text: len(tokenizer.encode(text, add_special_tokens=False).ids),
    )[LAPTOP_DIAGNOSTIC_TOKENS]
    units = unitize(tier, lambda text: tokenizer.encode(text, add_special_tokens=False).offsets)
    lexical = Lexical(units, run.directory / "indexes" / "development-bm25")
    sample = teacher_panel(
        [question for question in cohort.exposed if question.gold], SEED + 3, LAPTOP_PROFILE_QUERIES
    )
    candidates = {question.id: lexical.rank(question.text, limit=50) for question in sample}
    if any(len(items) != 50 for items in candidates.values()):
        raise ValueError("The diagnostic candidate pool did not produce 50 units for each query")
    run.payload["laptop_sample"] = {
        "tokens": tokens,
        "documents": len(tier),
        "queries": [question.id for question in sample],
    }
    _register(run, RERANKER)
    profiles = profile_bench(
        fetch(RERANKER, RERANKER.assets[1], CACHE),
        fetch(RERANKER, RERANKER.assets[0], CACHE),
        sample,
        units,
        candidates,
    )
    run.payload["reranker_profiles"] = profiles
    run.stage(
        "Reranker",
        "measured",
        (
            "Profiled original, bucketed, and shortened settings on fixed development candidates. "
            "The report retains phase timings and candidate IDs."
        ),
    )
    run.publish("laptop in progress")
    comparisons: list[dict[str, object]] = []
    choices: tuple[tuple[Release, Literal["mean", "cls", "last"]], ...] = (
        (ENCODER, "mean"),
        (GRANITE, "cls"),
        (QWEN_EMBED, "last"),
    )
    for release, pooling in choices:
        LOG.info("Screening a licensed encoder on fixed candidates: %s", release.name)
        try:
            if release != ENCODER:
                _register(run, release)
            encoder = ScaleEncoder(
                fetch(release, release.assets[1], CACHE),
                fetch(release, release.assets[0], CACHE),
                CPU_THREADS,
                pooling,
            )
            screen = encoder_screen(encoder, sample, units, candidates, release.name)
            comparisons.append(screen)
            del encoder
        except (OSError, ValueError, httpx.HTTPError) as error:
            run.stage(release.name, "blocked", str(error))
    run.payload["comparisons"] = comparisons
    run.stage(
        "Embedding screen",
        "measured" if comparisons else "blocked",
        "Scored 50 fixed lexical candidates per development query. "
        "The full-tier dense comparison remains in the reference phase.",
    )
    if options.gist_port is not None:
        _register(run, GIST)
        chat = LocalChat(options.gist_port, fetch(GIST, GIST.assets[0], CACHE))
        try:
            examples = [
                {"source_id": doc.id, "version": doc.version, "gist": chat.gist(doc.text)}
                for doc in tier[:8]
                if doc.text.strip()
            ]
        finally:
            chat.close()
        write_jsonl(run.directory / "gist-examples.jsonl", examples)
        run.payload["gist_probe"] = {
            "count": len(examples),
            "model": GIST.name,
            "revision": GIST.revision,
            "weights_sha256": chat.weights_sha256,
            "runtime": chat.runtime,
        }
        run.stage(
            "Small-model gists",
            "measured",
            "Generated CPU gists for a source-linked smoke sample. "
            "Reference hierarchy quality requires the matched tier runs.",
        )
    else:
        run.stage("Small-model gists", "pending", "Supply a local, verified gist endpoint.")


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
        if options.phase == "teacher":
            if (
                options.teacher_port is None
                or options.panel is None
                or options.model_manifest is None
            ):
                raise ValueError(
                    "The teacher phase needs --teacher-port, --panel and --model-manifest"
                )
            _register(run, TEACHER)
            _register(run, TEACHER_GGUF)
            record_panel(
                options.teacher_port,
                options.model_manifest,
                options.panel,
                options.output,
                run.payload,
                run.publish,
            )
            run.stage("Reference retrieval", "imported", "Read the frozen CPU candidate panel.")
            run.stage("Offline teacher", "measured", "Scored the matched CPU candidate panel.")
            run.publish("teacher reference measured")
            return 0
        run.payload["licenses"] = [license_record(ONYX, CACHE)]
        question_path = fetch(ONYX, ONYX.assets[0], CACHE)
        document_path = fetch(ONYX, ONYX.assets[1], CACHE)
        cohort = _cohorts(run, options.pilot_splits, questions(question_path), document_path)
        if options.phase == "laptop":
            with threadpool_limits(limits=CPU_THREADS):
                _laptop(run, cohort, document_path, options)
            run.publish("laptop measured; reference pending")
        else:
            if options.gist_port is None:
                raise ValueError("Reference CPU runs require the verified loopback gist endpoint")
            with threadpool_limits(limits=16):
                reference_cpu(
                    options.output,
                    CACHE,
                    document_path,
                    cohort,
                    options.gist_port,
                    options.diagnostic_results,
                    options.embedding,
                    run.payload,
                    run.publish,
                )
            measured = cast("list[dict[str, object]]", run.payload["comparisons"])
            audit_fields = ("invalid_citations", "unauthorized_units")
            if any(
                cast("dict[str, int]", row["audit"])[key]
                for row in measured
                for key in audit_fields
            ):
                raise ValueError("Reference citation or access audit failed")
            run.stage("Reference retrieval", "measured", "Completed all matched CPU tiers.")
            run.publish("reference CPU measured; teacher pending")
    except (KeyError, OSError, ValueError, httpx.HTTPError) as error:
        run.stage("Inputs", "failed", str(error))
        run.publish("failed")
        raise
    return 0
