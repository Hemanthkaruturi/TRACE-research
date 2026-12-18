"""Runs the product-brief track for one package and corpus mode (spec 004 FR-2-FR-7)."""

import json
import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import asdict, replace
from pathlib import Path
from typing import cast

import numpy as np
from tokenizers import Tokenizer

from config.product_brief import BUDGETS, HAND_CODENAMES
from config.scale_sources import GLINER, QWEN_EMBED
from config.sources import ENCODER, RERANKER, SEED, USD_PER_CPU_SECOND
from connectors.corpus.baseline import Baseline, baseline_cards, select_documents
from connectors.corpus.product_package import Package
from connectors.corpus.releases import fetch
from connectors.corpus.scale_inputs import scale_license
from connectors.search.product_track import (
    FAILURES,
    SELECTIVE_TYPES,
    Mode,
    Names,
    ProductModels,
    SystemRun,
    embedded,
    latency,
    run_system,
    systems,
)
from connectors.search.scale_models import GLiNER, ProfileReranker, ScaleEncoder
from connectors.search.scale_reference import ReusedVectors, field_card
from core.retrieval.benchmark import serving_cost
from core.retrieval.codenames import Codename, CodenameBook, codenames
from core.retrieval.context import (
    block_outline,
    heading_frame,
    readable_title,
    text_outline,
    title_frame,
)
from core.retrieval.corpus import Offsets, Unit, table_units, unitize
from core.retrieval.product_brief import (
    METRICS,
    WORDINGS,
    Wording,
    compare,
    failures,
    false_confidence,
    per_metric,
    score_run,
    slices,
)
from core.retrieval.product_match import product_match

LOG = logging.getLogger(__name__)
THREADS = 16
# The 10M dense vectors a haystack run reuses from the fixes run, by model.
DENSE_MODELS = ("bge-micro", "qwen3-0.6b")


def _reindexed(units: Sequence[Unit], start: int) -> list[Unit]:
    return [replace(unit, index=start + n) for n, unit in enumerate(units)]


def unit_lengths(units: Sequence[Unit], package_files: set[str]) -> dict[str, dict[str, float]]:
    """Token-length percentiles per source: each package file type, and the haystack."""
    groups: dict[str, list[int]] = {}
    for unit in units:
        kind = unit.source_id.rsplit(".", 1)[-1] if unit.source_id in package_files else "haystack"
        groups.setdefault(kind, []).append(unit.tokens)
    return {
        kind: {"units": len(lengths)}
        | {
            f"p{q}": float(np.percentile(np.asarray(lengths, dtype=np.float64), q))
            for q in (10, 50, 90, 100)
        }
        for kind, lengths in sorted(groups.items())
    }


def standalone(package: Package, offsets: Offsets, fields: GLiNER) -> Mode:
    docs = package.documents
    units = table_units(docs, package.blocks, offsets)
    outlines = {doc.id: block_outline(package.blocks[doc.id]) for doc in docs}
    framed = {
        "title": table_units(docs, package.blocks, offsets, frame=title_frame),
        "title and heading": table_units(
            docs, package.blocks, offsets, frame=heading_frame(outlines)
        ),
    }
    windows = unitize(docs, offsets)
    cards = {doc.id: field_card(doc, fields) for doc in docs}
    tokens = sum(u.tokens for u in windows)
    return Mode("standalone", docs, units, framed, windows, cards, tokens)


def haystack(
    package: Package,
    baseline: Baseline,
    document_path: Path,
    offsets: Offsets,
    fields: GLiNER,
    vectors: Path | None,
) -> Mode:
    """The package's files after the RFC-0002 10M tier, which is unitized as in that run."""
    selected = select_documents(document_path, baseline.tiers["10M"])
    tier = [selected[key] for key in baseline.tiers["10M"]]
    tier_units = unitize(tier, offsets)
    # The package's context rule, applied to the haystack pages too (spec 004 FR-3).
    outlines = {doc.id: text_outline(doc.text) for doc in tier}
    tier_framed = {
        "title": unitize(tier, offsets, frame=title_frame),
        "title and heading": unitize(tier, offsets, frame=heading_frame(outlines)),
    }
    own = standalone(package, offsets, fields)
    cards = baseline_cards(baseline) | own.cards
    tokens = json.loads((baseline.directory / "tiers.json").read_text())["10M"]["tokens"]
    reused: dict[str, ReusedVectors] = {}
    keys = [(u.source_id, u.version, u.start, u.end) for u in tier_units]
    for label in DENSE_MODELS if vectors is not None else ():
        path = cast("Path", vectors) / "10M" / f"{label}.npy"
        matrix = np.load(path, mmap_mode="r")
        if len(matrix) != len(tier_units):
            raise ValueError(f"{path} holds {len(matrix)} vectors for {len(tier_units)} units")
        reused[label] = ReusedVectors(
            {key: np.array(row) for key, row in zip(keys, matrix, strict=True)}
        )
    return Mode(
        "haystack",
        [*tier, *package.documents],
        [*tier_units, *_reindexed(own.units, len(tier_units))],
        {
            variant: [*tier_framed[variant], *_reindexed(framed, len(tier_units))]
            for variant, framed in own.framed.items()
        },
        [*tier_units, *_reindexed(own.windows, len(tier_units))],
        cards,
        tokens + own.tokens,
        reused,
    )


def _hand() -> CodenameBook:
    names = {
        code: Codename(code, product, ("hand-written",)) for code, product in HAND_CODENAMES.items()
    }
    return CodenameBook(names, ())


def _run_file(path: Path, run: SystemRun, units: Sequence[Unit]) -> None:
    with path.open("w") as handle:
        for qid, answer in run.answers.items():
            rows = [
                {"file": kept.file, "text": kept.text, "score": kept.score}
                for kept in run.returned(qid, units)
            ]
            handle.write(json.dumps({"qid": qid, "fold": answer.fold, "results": rows}) + "\n")


def _cells(
    package: Package,
    mode: Mode,
    runs: dict[tuple[str, Wording], SystemRun],
    units: dict[str, Sequence[Unit]],
) -> list[dict[str, object]]:
    extracted = {doc.id: doc.text for doc in package.documents}
    file_units: dict[str, list[str]] = {}
    for unit in mode.units:
        file_units.setdefault(unit.source_id, []).append(unit.evidence)
    questions = package.questions
    rows: list[dict[str, object]] = []
    for budget in BUDGETS:
        scored = {
            key: score_run(
                questions, {q: run.returned(q, units[key[0]]) for q in run.answers}, budget
            )
            for key, run in runs.items()
        }
        for (system, wording), run in runs.items():
            table = per_metric(scored[(system, wording)].scores)
            base = scored.get(("S1 BM25", wording))
            reference = per_metric(base.scores) if base else {}
            thresholds = {qid: answer.threshold for qid, answer in run.answers.items()}
            cpu = sum(answer.cpu_s for answer in run.answers.values())
            rows.append(
                {
                    "system": system,
                    "mode": mode.name,
                    "wording": wording,
                    "budget": budget,
                    "per_question": table,
                    "metrics": {
                        name: compare(table.get(name, {}), reference.get(name, {}), name, SEED)
                        for name in METRICS
                    },
                    "negatives": false_confidence(questions, scored[(system, wording)], thresholds),
                    "slices": slices(questions, scored[(system, wording)]),
                    "failures": failures(
                        questions, scored[(system, wording)], extracted, file_units, wording
                    ),
                    "latency": latency(run),
                    "cost": {
                        "index_bytes": run.build.bytes,
                        "build_elapsed_s": run.build.elapsed,
                        "index_usd_per_1m_tokens": run.build.cpu
                        * USD_PER_CPU_SECOND
                        * 1e6
                        / max(1, mode.tokens),
                        "usd_per_1k_queries": serving_cost(
                            cpu, len(run.answers), USD_PER_CPU_SECOND
                        ),
                    },
                    "audit": dict(run.audit),
                }
            )
    return rows


def product_cpu(
    directory: Path,
    cache: Path,
    package: Package,
    make_mode: Callable[[Offsets, GLiNER], Mode],
    payload: dict[str, object],
    publish: Callable[[str], None],
) -> None:
    tokenizer_path = fetch(ENCODER, ENCODER.assets[0], cache)
    raw = Tokenizer.from_file(str(tokenizer_path))
    raw.no_padding()
    raw.no_truncation()

    def offsets(text: str) -> list[tuple[int, int]]:
        spans: list[tuple[int, int]] = raw.encode(text, add_special_tokens=False).offsets
        return spans

    models = ProductModels(
        ScaleEncoder(fetch(ENCODER, ENCODER.assets[1], cache), tokenizer_path, THREADS, "mean"),
        # As in the RFC-0003 fixes run: last-token pooling, cut to 384 dimensions.
        ScaleEncoder(
            fetch(QWEN_EMBED, QWEN_EMBED.assets[1], cache),
            fetch(QWEN_EMBED, "tokenizer.json", cache),
            THREADS,
            "last",
        ),
        ProfileReranker(
            fetch(RERANKER, RERANKER.assets[1], cache),
            fetch(RERANKER, RERANKER.assets[0], cache),
            THREADS,
        ),
        GLiNER(
            fetch(GLINER, GLINER.assets[1], cache), fetch(GLINER, GLINER.assets[0], cache), THREADS
        ),
    )
    payload["licenses"] = [
        scale_license(release, cache) for release in (ENCODER, QWEN_EMBED, RERANKER, GLINER)
    ]
    payload["package"] = asdict(package.entry) | {
        "parser_failures": package.failures,
        "failed_files": package.failed_files,
        "questions_sha256": package.questions_sha256,
    }
    run_mode(
        directory, package, make_mode(offsets, models.fields), models, offsets, payload, publish
    )


def package_files(package: Package) -> set[str]:
    return {doc.id for doc in package.documents}


def run_mode(
    directory: Path,
    package: Package,
    mode: Mode,
    models: ProductModels,
    offsets: Offsets,
    payload: dict[str, object],
    publish: Callable[[str], None],
) -> None:
    """Every system on both wordings over one corpus mode; scores, run files and failures."""
    book = codenames(package.documents)
    payload["codenames"] = {
        "built": {code: asdict(item) for code, item in book.names.items()},
        "unparsed": [list(item) for item in book.unparsed],
        "hand_written": HAND_CODENAMES,
    }
    names = Names(book, _hand(), product_match(book))
    payload["document_context"] = {
        "titles": {doc.id: readable_title(doc) for doc in package.documents},
        "headings": {
            doc.id: len(block_outline(package.blocks[doc.id])) for doc in package.documents
        },
        "units_with_new_text": {
            variant: sum(
                a.index_text != b.index_text for a, b in zip(mode.units, framed, strict=True)
            )
            for variant, framed in mode.framed.items()
        },
    }
    own = [unit for unit in mode.units if unit.source_id in package_files(package)]
    payload["selective_embedding"] = {
        "file_types": list(SELECTIVE_TYPES),
        "package_tokens_embedded": sum(unit.tokens for unit in own if embedded(unit)),
        "package_tokens": sum(unit.tokens for unit in own),
    }
    files = package_files(package)
    payload["unit_lengths"] = {
        "table-aware": unit_lengths(mode.units, files),
        "256-token windows": unit_lengths(mode.windows, files),
    }
    docs = {doc.id: doc for doc in mode.documents}
    runs: dict[tuple[str, Wording], SystemRun] = {}
    units: dict[str, Sequence[Unit]] = {}
    failed: list[dict[str, str]] = []
    (directory / "runs").mkdir(parents=True)
    for system in systems(mode, models, names, directory / "index", offsets):
        units[system.name] = system.units
        for wording in WORDINGS:
            try:
                run = run_system(system, package.questions, wording, docs)
            except FAILURES as error:
                failed.append(
                    {
                        "system": system.name,
                        "wording": wording,
                        "failed": f"{type(error).__name__}: {error}",
                    }
                )
                continue
            runs[(system.name, wording)] = run
            slug = re.sub(r"[^a-z0-9]+", "-", system.name.lower()).strip("-")
            _run_file(directory / "runs" / f"{slug}-{mode.name}-{wording}.jsonl", run, system.units)
            publish(f"product {mode.name}: {system.name} ({wording})")
    payload["mode"] = mode.name
    payload["failed_cells"] = failed
    payload["cells"] = _cells(package, mode, runs, units)
