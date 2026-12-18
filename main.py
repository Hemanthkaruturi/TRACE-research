import json
import logging
import platform
from pathlib import Path
from typing import Literal, cast

import httpx
from threadpoolctl import threadpool_limits
from tokenizers import Tokenizer

from config.paraphrase import CHECKER, REWRITER
from config.scale_sources import (
    GIST,
    GRANITE,
    LAPTOP_DIAGNOSTIC_TOKENS,
    LAPTOP_PROFILE_QUERIES,
    QWEN_EMBED,
    TEACHER,
    TEACHER_GGUF,
)
from config.sources import CPU_THREADS, ENCODER, ONYX, RERANKER, SEED, Release
from config.teachers import TEACHERS, openrouter_key
from connectors.corpus.annotation_runner import CACHE, annotate, register
from connectors.corpus.baseline import (
    gold_answers,
    read_baseline,
    read_paraphrases,
    select_documents,
)
from connectors.corpus.releases import (
    documents,
    fetch,
    license_record,
    questions,
    rows,
)
from connectors.llm.local import LocalChat
from connectors.llm.paraphrase_run import ParaphraseItem, paraphrase
from connectors.llm.teacher_run import local_events, record_panel, run_hosted_panel
from connectors.results.scale_report import (
    ScaleRun,
    read_pilot_split,
    review_fixes_run,
    write_json,
    write_jsonl,
)
from connectors.search.fixes_reference import fixes_cpu
from connectors.search.lexical import Lexical
from connectors.search.reference_runner import reference_cpu
from connectors.search.scale_diagnostics import encoder_screen, profile_bench
from connectors.search.scale_models import ScaleEncoder
from core.retrieval.corpus import Question, make_tiers, select_pool, unitize
from core.retrieval.overlap import shared_words
from core.retrieval.scale import (
    Cohort,
    cohort_summary,
    fixes_outcome,
    partition,
    teacher_panel,
    without_sources,
)
from entrypoints.cli.pilot import ScaleOptions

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


def _laptop(run: ScaleRun, cohort: Cohort, doc_path: Path, options: ScaleOptions) -> None:
    annotate(run)
    run.publish("laptop in progress")
    register(run, ENCODER)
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
    register(run, RERANKER)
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
                register(run, release)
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
        register(run, GIST)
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


def _teacher(run: ScaleRun, options: ScaleOptions) -> None:
    if options.panel is None:
        raise ValueError("The teacher phase needs --panel")
    if options.teacher == "openrouter":
        for teacher in TEACHERS:
            register(run, teacher.release)
        events = run_hosted_panel(openrouter_key(), options.panel)
    else:
        if options.teacher_port is None or options.model_manifest is None:
            raise ValueError("The local teacher needs --teacher-port and --model-manifest")
        register(run, TEACHER)
        register(run, TEACHER_GGUF)
        events = local_events(options.teacher_port, options.model_manifest, options.panel)
    record_panel(events, options.output, run.payload, run.publish)


def _paraphrase(run: ScaleRun, options: ScaleOptions) -> None:
    if options.baseline is None:
        raise ValueError("The paraphrase phase needs --baseline")
    baseline = read_baseline(options.baseline)
    register(run, REWRITER.release)
    register(run, CHECKER.release)
    question_path = fetch(ONYX, ONYX.assets[0], CACHE)
    cohort = partition(questions(question_path), baseline.exposed)
    holdout = without_sources(cohort.holdout, baseline.ambiguous)
    gold = select_documents(
        fetch(ONYX, ONYX.assets[1], CACHE), {key for q in holdout for key in q.gold}
    )
    answers = gold_answers(question_path)
    items = [
        ParaphraseItem(
            q.id,
            q.text,
            shared_words(q.text, [gold[key].title + "\n" + gold[key].text for key in q.gold]),
            answers[q.id],
        )
        for q in holdout
    ]
    run.payload["baseline_run"] = {"directory": str(baseline.directory), "commit": baseline.commit}
    written: dict[str, dict[str, object]] = {}
    with (options.output / "paraphrases.jsonl").open("w") as out:

        def write(row: dict[str, object]) -> None:
            written[str(row["id"])] = row
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()

        summary = paraphrase(items, openrouter_key(), write, SEED)
    run.payload["paraphrase"] = summary
    review = cast("list[str]", summary["review_ids"])
    write_jsonl(
        options.output / "review-sample.jsonl",
        [
            {key: written[qid].get(key) for key in ("id", "original", "rewrite")} | {"decision": ""}
            for qid in review
        ],
    )


def _fixes(run: ScaleRun, options: ScaleOptions) -> None:
    if options.baseline is None or options.paraphrases is None:
        raise ValueError("The fixes phase needs --baseline and --paraphrases")
    baseline = read_baseline(options.baseline)
    cohort = partition(questions(fetch(ONYX, ONYX.assets[0], CACHE)), baseline.exposed)
    cohort = Cohort(
        without_sources(cohort.exposed, baseline.ambiguous),
        without_sources(cohort.holdout, baseline.ambiguous),
    )
    paraphrased, counts = read_paraphrases(options.paraphrases, cohort.holdout)
    run.payload["baseline_run"] = {"directory": str(baseline.directory), "commit": baseline.commit}
    run.payload["paraphrased_questions"] = counts | {"source": str(options.paraphrases)}
    with threadpool_limits(limits=16):
        fixes_cpu(
            options.output,
            CACHE,
            fetch(ONYX, ONYX.assets[1], CACHE),
            baseline,
            cohort,
            paraphrased,
            run.payload,
            run.publish,
        )


def run_scale(options: ScaleOptions, git_commit: str | None) -> int:
    if not git_commit:
        raise ValueError("A local Git commit is required for scored benchmark runs")
    if options.phase == "review" and options.fixes_run and options.review:
        review_fixes_run(options.fixes_run, options.review, options.output, SEED)
        return 0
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
        if options.phase == "paraphrase":
            _paraphrase(run, options)
            stopped = run.payload["paraphrase"]["stopped"]  # type: ignore[index]
            run.stage(
                "Paraphrased questions",
                "stopped at spending cap" if stopped else "measured",
                str(stopped or "Rewrote and checked the holdout questions."),
            )
            run.publish("paraphrases written")
            return 0
        if options.phase == "fixes":
            run.payload["licenses"] = [license_record(ONYX, CACHE)]
            _fixes(run, options)
            status, detail = fixes_outcome(
                cast("list[dict[str, object]]", run.payload["comparisons"])
            )
            run.stage("Reference retrieval", status, detail)
            run.publish(f"fixes {status}")
            return 0
        if options.phase == "teacher":
            _teacher(run, options)
            run.stage("Reference retrieval", "imported", "Read the frozen CPU candidate panel.")
            stopped = run.payload.get("teacher_stopped")
            if stopped:
                run.stage("Offline teacher", "stopped at spending cap", str(stopped))
            else:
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
                    not options.skip_full,
                    options.gist_parallel,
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
            scope = (
                "the 10M and 20M tiers; full corpus skipped" if options.skip_full else "all tiers"
            )
            run.stage("Reference retrieval", "measured", f"Completed matched CPU runs for {scope}.")
            run.publish("reference CPU measured; teacher pending")
    except (KeyError, OSError, ValueError, httpx.HTTPError) as error:
        run.stage("Inputs", "failed", f"{type(error).__name__}: {error}")
        run.publish("failed")
        raise
    return 0
