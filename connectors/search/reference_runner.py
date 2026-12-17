import json
import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import asdict
from itertools import zip_longest
from pathlib import Path
from typing import cast

from tokenizers import Tokenizer

from config.scale_sources import GIST, GLINER, GRANITE, QWEN_EMBED, SCALE_TARGETS
from config.sources import ENCODER, RERANKER, SEED
from connectors.corpus.releases import documents, fetch
from connectors.corpus.scale_inputs import scale_license
from connectors.llm.local import LocalChat
from connectors.results.scale_report import write_json, write_jsonl
from connectors.search.scale_models import GLiNER, ProfileReranker, ProfileSettings, ScaleEncoder
from connectors.search.scale_reference import ReferenceModels, ReferenceSearch, Tier
from core.retrieval.corpus import Document, stable_order
from core.retrieval.routing import RoutingCard
from core.retrieval.scale import Cohort, drop_ambiguous, teacher_panel, without_sources

LOG = logging.getLogger(__name__)


def reference_cpu(
    directory: Path,
    cache: Path,
    document_path: Path,
    cohort: Cohort,
    gist_port: int,
    diagnostic_results: Path,
    embedding: str,
    include_full: bool,
    gist_workers: int,
    payload: dict[str, object],
    publish: Callable[[str], None],
) -> None:
    threads = 16
    licenses = cast("list[dict[str, str]]", payload["licenses"])
    alternative = GRANITE if embedding == "granite" else QWEN_EMBED
    for release in (ENCODER, alternative, RERANKER, GLINER, GIST):
        licenses.append(scale_license(release, cache))
    diagnostic = json.loads(diagnostic_results.read_text())
    profiles = diagnostic["reranker_profiles"]
    optimum = max(
        profiles, key=lambda profile: (profile["ndcg10"]["value"], -profile["added_ms"]["value"])
    )
    settings = ProfileSettings(**{**optimum["config"], "threads": threads})
    payload["rerank_settings"] = asdict(settings)
    payload["diagnostic_commit"] = diagnostic["git_commit"]
    payload["reference_cpu_threads"] = threads
    tokenizer_path = fetch(ENCODER, ENCODER.assets[0], cache)
    original = ScaleEncoder(
        fetch(ENCODER, ENCODER.assets[1], cache), tokenizer_path, threads, "mean"
    )
    stronger = ScaleEncoder(
        fetch(alternative, alternative.assets[1], cache),
        fetch(alternative, "tokenizer.json", cache),
        threads,
        "cls" if embedding == "granite" else "last",
    )
    reranker = ProfileReranker(
        fetch(RERANKER, RERANKER.assets[1], cache),
        fetch(RERANKER, RERANKER.assets[0], cache),
        threads,
    )
    gliner = GLiNER(
        fetch(GLINER, GLINER.assets[1], cache), fetch(GLINER, GLINER.assets[0], cache), threads
    )
    raw = Tokenizer.from_file(str(tokenizer_path))
    raw.no_padding()
    raw.no_truncation()

    try:
        chat = LocalChat(gist_port, fetch(GIST, GIST.assets[0], cache))
    except ValueError as error:
        raise ValueError(f"Reference gist endpoint verification failed: {error}") from error
    payload["gist_runtime"] = {
        "build": chat.runtime,
        "sha256": chat.weights_sha256,
        "parallel_requests": gist_workers,
    }
    encoder_set = ReferenceModels(
        {"bge-micro": original, embedding: stronger}, reranker, settings, gliner, chat, gist_workers
    )
    all_results: list[dict[str, object]] = []
    all_examples: list[dict[str, object]] = []
    panel_output: list[dict[str, object]] = []
    payload["comparisons"] = all_results
    try:
        complete, ambiguous = drop_ambiguous(list(documents(document_path)))
        # The panel was preregistered on the full holdout; derive it before excluding questions.
        panel = without_sources(teacher_panel(cohort.holdout, SEED + 4, 40), ambiguous)
        excluded = [q.id for q in cohort.exposed + cohort.holdout if q.gold & ambiguous]
        cohort = Cohort(
            without_sources(cohort.exposed, ambiguous), without_sources(cohort.holdout, ambiguous)
        )
        payload["ambiguous_source_ids"] = sorted(ambiguous)
        payload["questions_excluded_for_ambiguous_evidence"] = excluded
        required = frozenset(
            key for question in cohort.exposed + cohort.holdout for key in question.gold
        )
        tiers = _tiers(complete, required, raw, include_full)
        # Only the tier documents are needed from here; the rest of the corpus would crowd
        # the gist model out of memory on the laptop.
        del complete
        write_json(
            directory / "tiers.json",
            {
                tier.label: {"tokens": tier.tokens, "source_ids": [doc.id for doc in tier.docs]}
                for tier in tiers
            },
        )
        with (directory / "routing-cards.jsonl").open("a") as card_out:

            def checkpoint(_name: str, card: RoutingCard) -> None:
                card_out.write(json.dumps(asdict(card), ensure_ascii=False) + "\n")
                card_out.flush()

            search = ReferenceSearch(
                encoder_set,
                lambda text: raw.encode(text, add_special_tokens=False).offsets,
                checkpoint,
            )
            for tier in tiers:
                LOG.info("Reference CPU tier %s begins (%s documents)", tier.label, len(tier.docs))
                part: dict[str, list[list[dict[str, object]]]] = defaultdict(list)
                cpu: dict[str, dict[str, dict[str, float]]] = defaultdict(dict)
                for row, observation in search.measure_tier(
                    tier, cohort, directory / tier.label, frozenset(q.id for q in panel)
                ):
                    candidates = cast(
                        "dict[str, list[dict[str, object]]]", row.pop("teacher_candidates")
                    )
                    for question in panel:
                        if question.id in candidates:
                            part[question.id].append(candidates[question.id])
                        cpu[question.id][str(row["variant"])] = observation.metrics[question.id]
                    all_results.append(row)
                    all_examples.extend(
                        {"tier": tier.label, "variant": row["variant"], **item}
                        for item in observation.examples
                    )
                    write_jsonl(directory / "citations.jsonl", all_examples)
                    publish("reference CPU in progress")
                for question in panel:
                    distinct: dict[object, dict[str, object]] = {}
                    for round_of_hits in zip_longest(*part[question.id]):
                        for hit in round_of_hits:
                            if hit is not None:
                                distinct.setdefault(hit["source_id"], hit)
                    panel_output.append(
                        {
                            "tier": tier.label,
                            "question_id": question.id,
                            "question": question.text,
                            "category": question.category,
                            "gold_source_ids": sorted(question.gold),
                            "candidates": list(distinct.values())[:24],
                            "cpu_variant_scores": cpu[question.id],
                        }
                    )
                write_jsonl(directory / "teacher-panel.jsonl", panel_output)
        payload["teacher_panel_rows"] = len(panel_output)
    finally:
        chat.close()


def _tiers(
    complete: list[Document], required: frozenset[str], raw: Tokenizer, include_full: bool
) -> list[Tier]:
    gold = [doc for doc in complete if doc.id in required]
    rest = sorted(
        (doc for doc in complete if doc.id not in required),
        key=lambda doc: stable_order(SEED, doc.id),
    )
    ordered = gold + rest
    tiers = []
    count = 0
    goal = iter(SCALE_TARGETS)
    threshold = next(goal, None)
    for left in range(0, len(ordered), 128):
        batch = raw.encode_batch(
            [doc.text for doc in ordered[left : left + 128]], add_special_tokens=False
        )
        for i, encoding in enumerate(batch, left + 1):
            count += len(encoding.ids)
            if threshold is not None and count >= threshold and i >= len(gold):
                tiers.append(Tier(f"{threshold // 1_000_000}M", count, ordered[:i]))
                threshold = next(goal, None)
        if threshold is None and not include_full:
            break
    if threshold is not None:
        raise ValueError(f"The full pinned corpus did not reach {threshold:,} tokens")
    if include_full:
        tiers.append(Tier("full", count, ordered))
    return tiers
