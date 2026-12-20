"""Wiring for the cross-domain confirmation (spec 005): load one domain, run the five frozen
systems, and write the run record."""

import hashlib
import json
import logging
import platform
import shutil
from dataclasses import asdict, replace
from functools import cache, partial
from pathlib import Path
from time import perf_counter
from typing import Any

from threadpoolctl import threadpool_limits
from tokenizers import Tokenizer

from config.confirmation import (
    ALIAS_SHEETS,
    BLIND_DESCRIPTIONS,
    BLIND_QUESTIONS,
    FROZEN_SAMPLES,
    GRADING,
    OPUS_PARAPHRASES,
    PENDING_AT_FREEZE,
    SEC_FILINGS,
    SEC_SAMPLE,
    SEC_YEAR,
    SEED,
    SPOT_AGREEMENT,
    SPOT_CHECKER,
)
from config.domains import LEGALBENCH_SOURCES, DomainSource
from config.scale_sources import QWEN_EMBED
from config.secrets import env_value
from config.sources import ENCODER
from connectors.corpus.alias_ratings import (
    ANSWER,
    agreement,
    give_to_checker,
    opus_sheet,
    pass_agreement,
    rate_with_opus,
    read_sheet,
    settled_precision,
)
from connectors.corpus.annotation_runner import CACHE
from connectors.corpus.company_domains import ASTER, ERB, aster, enterprise
from connectors.corpus.domain_sources import Domain, beir, cleared, legalbench_archive
from connectors.corpus.edgar import NAME as SEC
from connectors.corpus.edgar import Edgar, draw_filings, sec_filings
from connectors.corpus.grading import (
    Candidate,
    blind_questions,
    judge,
    judge_check_sheet,
    labelled_questions,
    review_check_sheet,
    review_with_opus,
    reviewed,
    title_sample,
    write_questions,
)
from connectors.corpus.releases import fetch
from connectors.corpus.sheets import accepted
from connectors.corpus.wikinews import NAME as WIKINEWS
from connectors.corpus.wikinews import wikinews
from connectors.llm.claude_code import Session, grade
from connectors.llm.domain_paraphrases import generate
from connectors.results.confirmation_report import alias_precision_rows, confirmation_report
from connectors.results.environment import run_environment
from connectors.results.freeze import (
    FROZEN,
    changed_since,
    check_freeze,
    check_questions,
    question_lines,
    slug,
    write_freeze,
)
from connectors.search.domain_runner import pool_domain, run_domain
from connectors.search.product_runner import THREADS
from connectors.search.scale_models import ScaleEncoder
from core.retrieval.alias_gate import DomainPrecision, alias_precision
from core.retrieval.corpus import Offsets
from core.retrieval.domain_scoring import DomainQuestion
from entrypoints.cli.pilot import ConfirmationOptions

LOG = logging.getLogger(__name__)
# The frozen default indexes with full precision (RFC-0006 §3 row 19); the GPU batches more.
GPU_BATCH = 64
ERB_TIERS = {"EnterpriseRAG-Bench 10M": "10M", "EnterpriseRAG-Bench 20M": "20M"}
# Full precision for documents and queries (RFC-0006 §3 row 19; int8 was slower on the c3).
WEIGHTS = "onnx/model.onnx"


@cache
def _minilm() -> Tokenizer:
    tokenizer = Tokenizer.from_file(str(fetch(ENCODER, ENCODER.assets[0], CACHE)))
    tokenizer.no_padding()
    tokenizer.no_truncation()
    return tokenizer


def _tokens(text: str) -> int:
    """MiniLM tokens, the unit the RFC-0002 tiers and CORPUS_TOKEN_LIMITS count in."""
    return len(_minilm().encode(text, add_special_tokens=False).ids)


def _edgar() -> Edgar:
    return Edgar(env_value("EDGAR_USER_AGENT"), CACHE)


def sec_draw() -> int:
    """Draw and pin the SEC set (RFC-0006 Changes, 2026-12-19); commit the pin as a freeze
    amendment before any result, and before F1 writes questions."""
    cleared(SEC, pinned=False)
    pin = Path(SEC_FILINGS)
    if pin.exists():
        raise ValueError(f"{pin} exists: the SEC set is drawn once")
    record = draw_filings(_edgar(), SEC_YEAR, SEC_SAMPLE)
    pin.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    LOG.info("SEC: filings drawn from %s", record["population"])
    return 0


def _grading(step: str, name: str) -> Path:
    return Path(GRADING) / step / slug(name)


def _domain(name: str, wording: str) -> tuple[Domain, list[DomainSource]]:
    """Blind wordings are the base domain with the persona questions: without evidence for
    the pool phase, and with the labelled evidence once labels exist (FR-7)."""
    if wording == "blind-pool":
        domain, entries = _base_domain(name, "original")
        found = blind_questions(_grading("blind-questions", name) / "questions.jsonl")
        return replace(domain, questions=found, excluded={}), entries
    if wording == "blind":
        domain, entries = _base_domain(name, "original")
        found, unanswerable = labelled_questions(_grading("label", name) / "labels.jsonl")
        excluded = dict.fromkeys(unanswerable, "unanswerable in pool")
        return replace(domain, questions=found, excluded=excluded), entries
    return _base_domain(name, wording)


def _base_domain(name: str, wording: str) -> tuple[Domain, list[DomainSource]]:
    """The domain and its register entries; each loader refuses before download unless the
    entry is cleared (FR-13). Only the company domains have reviewed paraphrases yet."""
    if name in ERB_TIERS:
        return enterprise(ERB_TIERS[name], CACHE, wording), [cleared(ERB)]
    if name == ASTER:
        return aster(Path(), wording), [cleared(ASTER)]
    if wording == "paraphrase" and name in OPUS_PARAPHRASES:
        domain, entries = _base_domain(name, "original")
        rewrites = _reviewed_rewrites(name)
        found = [replace(q, text=rewrites[q.id]) for q in domain.questions if q.id in rewrites]
        return replace(domain, questions=found), entries
    if wording != "original":
        raise ValueError(f"{name} has no reviewed paraphrases")
    if name.startswith("BeIR/"):
        return beir(name, CACHE, _tokens), [cleared(name)]
    if name == "LegalBench-RAG":
        return legalbench_archive(CACHE), [cleared(source) for source in LEGALBENCH_SOURCES]
    if name == SEC:
        return sec_filings(_edgar(), Path(SEC_FILINGS)), [cleared(SEC)]
    if name == WIKINEWS:
        return wikinews(CACHE), [cleared(name)]
    raise ValueError(f"No loader for {name} yet")


def _with_index_costs(run: dict[str, Any]) -> dict[str, Any]:
    """A run that reused another host's vectors is costed by the run that embedded them."""
    if not run.get("vectors_from"):
        return run
    indexing = json.loads((Path(run["vectors_from"]).parent / "results.json").read_text())
    return run | {"index_costs": indexing.get("index_costs"), "index_device": indexing["device"]}


def _write_pools(
    options: ConfirmationOptions,
    domain: Domain,
    encoder: ScaleEncoder,
    offsets: Offsets,
    git_commit: str,
    begin: float,
) -> int:
    """The pool phase: index (embedding what is not reused) and write only the shuffled
    pools and their hash; no ranking or score is kept (FR-7)."""
    with threadpool_limits(limits=THREADS):
        pools, costs = pool_domain(
            domain, encoder, offsets, options.output / "domain", options.vectors_from
        )
    body = "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pools)
    # Each candidate carries one "document" key.
    candidates = body.count('"document":')
    folder = _grading("pool", domain.name)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "pools.jsonl").write_text(body)
    (folder / "pools.sha256").write_text(hashlib.sha256(body.encode()).hexdigest() + "\n")
    record = {
        "phase": "confirmation pool",
        "domain": domain.name,
        "git_commit": git_commit,
        "device": options.device,
        "weights": f"{QWEN_EMBED.name}@{QWEN_EMBED.revision}/{WEIGHTS}",
        "vectors_from": str(options.vectors_from) if options.vectors_from else None,
        "documents": len(domain.documents),
        "questions": len(domain.questions),
        "candidates": candidates,
        "index_costs": costs,
        "parse_failures": dict(domain.parse_failures),
        "wall_seconds": perf_counter() - begin,
    }
    (options.output / "results.json").write_text(json.dumps(record, indent=1))
    return 0


def _alias_sheets() -> dict[str, Path]:
    """Each domain's alias sheet of the current rating round, by domain name."""
    folder = Path(ALIAS_SHEETS)
    names = {slug(name): name for name in (*(n for n, _ in FROZEN_SAMPLES), *BLIND_QUESTIONS)}
    return {names[path.stem]: path for path in sorted(folder.glob("*.csv")) if path.stem in names}


def _graded(prompt: str, label: str, records: Path) -> Session:
    return grade(prompt, label, records)


def _g1_state(sheet: Path) -> tuple[DomainPrecision, str]:
    """A sheet's precision and whose ratings it rests on: Opus's, provisionally, until H1 has
    rated the check; then Opus's at 14 of 15 agreement, otherwise H1's full rating."""
    try:
        agreed, checked = agreement(sheet)
    except ValueError:
        rows = read_sheet(opus_sheet(sheet))
        ratings = [(row["kind"], row[ANSWER] == "yes") for row in rows]
        return alias_precision(ratings), f"Opus, provisional until {SPOT_CHECKER} checks"
    if agreed < SPOT_AGREEMENT:
        give_to_checker(sheet, full=True)
    return settled_precision(sheet)


def rate_aliases(output: Path) -> int:
    """G1 (RFC-0006 §7): two Opus passes per sheet in fresh sessions (the second shuffled);
    H1's 15-alias check copies; then the precision table with the passes' agreement."""
    sheets = _alias_sheets()
    if not sheets:
        raise ValueError(f"No alias sheets in {ALIAS_SHEETS}")
    precision, lines = {}, []
    for name, sheet in sheets.items():
        records = output / "grading" / "alias-rate" / slug(name)
        rate_with_opus(sheet, partial(_graded, records=records))
        give_to_checker(sheet)
        found, whose = _g1_state(sheet)
        precision[name] = found
        same, rated = pass_agreement(sheet)
        lines.append(
            f"- {name}: ratings from {whose}; the two Opus passes agree on {same} of {rated}"
        )
    output.mkdir(parents=True, exist_ok=True)
    body = ["# G1 alias precision", "", *alias_precision_rows(precision), "", *lines]
    (output / "G1.md").write_text("\n".join(body) + "\n")
    return 0


def _settled() -> dict[str, DomainPrecision]:
    """Precision for the report from every sheet Opus has rated."""
    return {
        name: _g1_state(sheet)[0]
        for name, sheet in _alias_sheets().items()
        if opus_sheet(sheet).exists()
    }


def write_report(options: ConfirmationOptions) -> int:
    """The report over finished domain runs (spec 005 FR-11)."""
    runs = [
        _with_index_costs(json.loads((run / "results.json").read_text())) for run in options.runs
    ]
    options.output.mkdir(parents=True, exist_ok=True)
    report = confirmation_report(runs, options.usd_per_hour or 0.0, _settled())
    (options.output / "report.md").write_text(report)
    return 0


def freeze(git_commit: str | None) -> int:
    """G0: write every question sample and the run spec; commit them by hand afterwards."""
    if not git_commit:
        raise ValueError("The freeze needs a local Git commit")
    if changed_since(git_commit):
        raise ValueError("Commit the code before freezing: " + ", ".join(changed_since(git_commit)))
    samples = {}
    blind = [
        (name, wording)
        for name in BLIND_QUESTIONS
        for wording, step, file in (
            ("blind-pool", "blind-questions", "questions.jsonl"),
            ("blind", "label", "labels.jsonl"),
        )
        if (_grading(step, name) / file).is_file()
    ]
    blind += [
        (name, "paraphrase")
        for name in OPUS_PARAPHRASES
        if (_grading("paraphrase-review", name) / "review--opus.csv").is_file()
    ]
    for name, wording in (*FROZEN_SAMPLES, *blind):
        domain, _ = _domain(name, wording)
        samples[(name, wording)] = question_lines(domain.questions)
        LOG.info("%s (%s): %d questions frozen", name, wording, len(domain.questions))
    write_freeze(git_commit, samples, PENDING_AT_FREEZE)
    return 0


def _reviewed_rewrites(name: str) -> dict[str, str]:
    """Accepted rewrites: Opus's review, provisional until H1's 15-row check (FR-6)."""
    sheet = _grading("paraphrase-review", name) / "review.csv"
    try:
        standing, _ = reviewed(sheet)
    except ValueError:
        standing = sheet.with_name("review--opus.csv")
    kept = accepted(standing)
    rows = read_sheet(sheet)
    return {row["question_id"]: row["paraphrase"] for row in rows if row["question_id"] in kept}


def review_paraphrases(name: str | None) -> int:
    """Generate (open-weight pipeline) and review (one Opus session) a domain's paraphrases."""
    if name not in OPUS_PARAPHRASES:
        raise ValueError(f"Opus reviews paraphrases only for {', '.join(OPUS_PARAPHRASES)}")
    domain, _ = _base_domain(name, "original")
    folder = _grading("paraphrase-review", name)
    sheet = generate(domain, folder, SEED)
    review_with_opus(sheet, partial(_graded, records=folder / "sessions"), f"review-{slug(name)}")
    review_check_sheet(sheet)
    return 0


def h1_packet(output: Path) -> int:
    """H1's spot-check sheets, with no Opus answer shown: 15 aliases and 15 paraphrase
    verdicts per domain, and 20 labels per labelled domain (overnight brief §9)."""
    folder = output / "H1"
    folder.mkdir(parents=True, exist_ok=True)
    copied = []
    for name, sheet in _alias_sheets().items():
        check = give_to_checker(sheet)
        copied.append(shutil.copy(check, folder / f"aliases-{slug(name)}.csv"))
    for name in OPUS_PARAPHRASES:
        sheet = _grading("paraphrase-review", name) / "review.csv"
        if sheet.with_name("review--opus.csv").exists():
            check = review_check_sheet(sheet)
            copied.append(shutil.copy(check, folder / f"paraphrases-{slug(name)}.csv"))
    for name in BLIND_QUESTIONS:
        labels = _grading("label", name) / "labels.jsonl"
        if not labels.exists():
            continue
        items = [json.loads(line) for line in labels.read_text().splitlines()]
        found = {i["id"]: [Candidate(**_fields(c)) for c in i["candidates"]] for i in items}
        path = folder / f"labels-{slug(name)}.csv"
        if not path.exists():
            judge_check_sheet(path, {i["id"]: i["text"] for i in items}, found)
        copied.append(path)
    LOG.info("H1 packet: %d sheets in %s", len(copied), folder)
    return 0


def _fields(candidate: dict[str, Any]) -> dict[str, Any]:
    return {key: candidate[key] for key in ("document", "title", "start", "end", "text")}


def write_blind_questions(name: str | None) -> int:
    """Three persona sessions given only the description and a title sample (FR-7)."""
    if name not in BLIND_QUESTIONS:
        raise ValueError(f"No blind questions are planned for {name}")
    domain, _ = _base_domain(name, "original")
    folder = _grading("blind-questions", name)
    titles = title_sample({doc.id: doc for doc in domain.documents})
    write_questions(
        slug(name),
        BLIND_DESCRIPTIONS[name],
        titles,
        BLIND_QUESTIONS[name],
        partial(_graded, records=folder / "sessions"),
        folder / "questions.jsonl",
    )
    return 0


def label_pools(name: str | None) -> int:
    """One Opus session per question over its pool; resumable, one JSON line per question."""
    if name is None:
        raise ValueError("The label phase needs --domain")
    pools = _grading("pool", name) / "pools.jsonl"
    check_pool_hash(pools)
    folder = _grading("label", name)
    folder.mkdir(parents=True, exist_ok=True)
    done_path = folder / "labels-partial.jsonl"
    done = (
        {json.loads(line)["id"] for line in done_path.read_text().splitlines()}
        if done_path.exists()
        else set()
    )
    for line in pools.read_text().splitlines():
        item = json.loads(line)
        if item["id"] in done:
            continue
        found = [Candidate(**c) for c in item["candidates"]]
        question = DomainQuestion(item["id"], item["text"], ())
        labels = judge(question, found, partial(_graded, records=folder / "sessions"))
        candidates = [asdict(c) | labels[c.key] for c in found]
        with done_path.open("a") as out:
            out.write(
                json.dumps(
                    {"id": item["id"], "text": item["text"], "candidates": candidates},
                    ensure_ascii=False,
                )
                + "\n"
            )
    order = [json.loads(line)["id"] for line in pools.read_text().splitlines()]
    by_id = {json.loads(line)["id"]: line for line in done_path.read_text().splitlines()}
    final = "".join(by_id[qid] + "\n" for qid in order)
    (folder / "labels.jsonl").write_text(final)
    (folder / "labels.sha256").write_text(hashlib.sha256(final.encode()).hexdigest() + "\n")
    return 0


def check_pool_hash(pools: Path) -> None:
    recorded = pools.with_suffix(".sha256").read_text().strip()
    if hashlib.sha256(pools.read_bytes()).hexdigest() != recorded:
        raise ValueError(f"{pools} does not match its recorded hash")


def encoder_and_offsets(device: str) -> tuple[ScaleEncoder, Offsets]:
    """The Qwen document encoder and the unit splitter's token offsets, as every run uses."""
    raw = Tokenizer.from_file(str(fetch(ENCODER, ENCODER.assets[0], CACHE)))
    raw.no_padding()
    raw.no_truncation()

    def offsets(text: str) -> list[tuple[int, int]]:
        spans: list[tuple[int, int]] = raw.encode(text, add_special_tokens=False).offsets
        return spans

    weights = fetch(QWEN_EMBED, WEIGHTS, CACHE)
    fetch(QWEN_EMBED, "onnx/model.onnx_data", CACHE)  # read by ONNX Runtime from weights' folder
    batch = GPU_BATCH if device == "cuda" else 16
    encoder = ScaleEncoder(
        weights,
        fetch(QWEN_EMBED, "tokenizer.json", CACHE),
        THREADS,
        "last",
        batch=batch,
        device=device,
    )
    return encoder, offsets


def run_confirmation(options: ConfirmationOptions, git_commit: str | None) -> int:
    if options.phase == "report":
        return write_report(options)
    if options.phase == "freeze":
        return freeze(git_commit)
    if options.phase == "sec-draw":
        return sec_draw()
    if options.phase == "g1":
        return rate_aliases(options.output)
    if options.phase == "blind-questions":
        return write_blind_questions(options.domain)
    if options.phase == "label":
        return label_pools(options.domain)
    if options.phase == "paraphrase-review":
        return review_paraphrases(options.domain)
    if options.phase == "h1-packet":
        return h1_packet(options.output)
    if not git_commit:
        raise ValueError("A local Git commit is required for scored benchmark runs")
    if options.domain is None:
        raise ValueError("The domain phase needs --domain")
    frozen = FROZEN.is_file()
    if frozen:
        check_freeze()
    options.output.mkdir(parents=True, exist_ok=False)
    encoder, offsets = encoder_and_offsets(options.device)
    begin = perf_counter()
    domain, entries = _domain(options.domain, options.wording)
    if frozen:
        check_questions(options.domain, options.wording, domain.questions)
    if not domain.questions:
        # Wikinews has blind questions only; they arrive with T015.
        raise ValueError(f"{options.domain} has no questions yet")
    if options.wording == "blind-pool":
        return _write_pools(options, domain, encoder, offsets, git_commit, begin)
    with threadpool_limits(limits=THREADS):
        result = run_domain(
            domain, encoder, offsets, options.output / "domain", options.vectors_from
        )
    payload = {
        "phase": "confirmation domain",
        # Before G0 there is no freeze; such runs are dry runs, not results (spec 005 FR-12).
        "frozen": frozen,
        "wording": options.wording,
        "git_commit": git_commit,
        "hardware": platform.platform(),
        "device": options.device,
        "environment": run_environment(),
        "seed": SEED,
        "register": [asdict(entry) for entry in entries],
        "weights": f"{QWEN_EMBED.name}@{QWEN_EMBED.revision}/{WEIGHTS}",
        "vectors_from": str(options.vectors_from) if options.vectors_from else None,
        "wall_seconds": perf_counter() - begin,
        **result,
    }
    (options.output / "results.json").write_text(json.dumps(payload, indent=1))
    return 0
