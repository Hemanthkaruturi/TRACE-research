"""Wiring for the cross-domain confirmation (spec 005): load one domain, run the five frozen
systems, and write the run record."""

import json
import logging
import platform
from dataclasses import asdict
from functools import cache, partial
from pathlib import Path
from time import perf_counter
from typing import Any

from threadpoolctl import threadpool_limits
from tokenizers import Tokenizer

from config.confirmation import (
    ALIAS_SHEETS,
    FROZEN_SAMPLES,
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
from connectors.corpus.releases import fetch
from connectors.corpus.wikinews import NAME as WIKINEWS
from connectors.corpus.wikinews import wikinews
from connectors.llm.claude_code import Session, grade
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
from connectors.search.domain_runner import run_domain
from connectors.search.product_runner import THREADS
from connectors.search.scale_models import ScaleEncoder
from core.retrieval.alias_gate import DomainPrecision, alias_precision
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


def _domain(name: str, wording: str) -> tuple[Domain, list[DomainSource]]:
    """The domain and its register entries; each loader refuses before download unless the
    entry is cleared (FR-13). Only the company domains have reviewed paraphrases yet."""
    if name in ERB_TIERS:
        return enterprise(ERB_TIERS[name], CACHE, wording), [cleared(ERB)]
    if name == ASTER:
        return aster(Path(), wording), [cleared(ASTER)]
    if wording != "original":
        raise ValueError(f"{name} has no reviewed paraphrases yet; they come with T015")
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


def _alias_sheets() -> dict[str, Path]:
    """Each domain's alias sheet of the current rating round, by domain name."""
    folder = Path(ALIAS_SHEETS)
    names = {slug(name): name for name, _ in FROZEN_SAMPLES}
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
    for name, wording in FROZEN_SAMPLES:
        domain, _ = _domain(name, wording)
        samples[(name, wording)] = question_lines(domain.questions)
        LOG.info("%s (%s): %d questions frozen", name, wording, len(domain.questions))
    write_freeze(git_commit, samples, PENDING_AT_FREEZE)
    return 0


def run_confirmation(options: ConfirmationOptions, git_commit: str | None) -> int:
    if options.phase == "report":
        return write_report(options)
    if options.phase == "freeze":
        return freeze(git_commit)
    if options.phase == "sec-draw":
        return sec_draw()
    if options.phase == "g1":
        return rate_aliases(options.output)
    if not git_commit:
        raise ValueError("A local Git commit is required for scored benchmark runs")
    if options.domain is None:
        raise ValueError("The domain phase needs --domain")
    frozen = FROZEN.is_file()
    if frozen:
        check_freeze()
    options.output.mkdir(parents=True, exist_ok=False)
    raw = Tokenizer.from_file(str(fetch(ENCODER, ENCODER.assets[0], CACHE)))
    raw.no_padding()
    raw.no_truncation()

    def offsets(text: str) -> list[tuple[int, int]]:
        spans: list[tuple[int, int]] = raw.encode(text, add_special_tokens=False).offsets
        return spans

    weights = fetch(QWEN_EMBED, WEIGHTS, CACHE)
    fetch(QWEN_EMBED, "onnx/model.onnx_data", CACHE)  # read by ONNX Runtime from weights' folder
    batch = GPU_BATCH if options.device == "cuda" else 16
    encoder = ScaleEncoder(
        weights,
        fetch(QWEN_EMBED, "tokenizer.json", CACHE),
        THREADS,
        "last",
        batch=batch,
        device=options.device,
    )
    begin = perf_counter()
    domain, entries = _domain(options.domain, options.wording)
    if frozen:
        check_questions(options.domain, options.wording, domain.questions)
    if not domain.questions:
        # Wikinews has blind questions only; they arrive with T015.
        raise ValueError(f"{options.domain} has no questions yet")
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
