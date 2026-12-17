import logging
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import numpy as np

from config.sources import SEED
from connectors.search.scale_models import ProfileReranker, ProfileSettings, ScaleEncoder
from core.retrieval.corpus import Question, Unit
from core.retrieval.scale import interval, retrieval_quality
from core.retrieval.scoring import Hit

LOG = logging.getLogger(__name__)


def profile_bench(
    weights: Path,
    tokenizer: Path,
    questions: Sequence[Question],
    units: Sequence[Unit],
    candidates: Mapping[str, list[Hit]],
) -> list[dict[str, object]]:
    originals = {q.id: retrieval_quality(q, candidates[q.id], units)["ndcg10"] for q in questions}
    profiles = []
    for name, settings in (
        ("original 272 tokens, batch 16, 4 threads", ProfileSettings()),
        ("length buckets, 272 tokens, 4 threads", ProfileSettings(bucket=True)),
        ("length buckets, 128 tokens, 8 threads", ProfileSettings(cap=128, bucket=True, threads=8)),
    ):
        LOG.info("Profiling CPU reranker: %s", name)
        ranker = ProfileReranker(weights, tokenizer, settings.threads)
        first = questions[0]
        ranker.score(first.text, candidates[first.id], units, settings)
        timings, quality = {}, {}
        for question in questions:
            ranked, timing = ranker.score(question.text, candidates[question.id], units, settings)
            timings[question.id] = timing
            quality[question.id] = retrieval_quality(question, ranked, units)["ndcg10"]
        statistics = {
            key: interval(
                {qid: values[key] for qid, values in timings.items()},
                SEED,
                statistic="p95" if key.endswith("_ms") else "mean",
            )
            for key in next(iter(timings.values()))
        }
        delta = interval(quality, SEED, paired=originals)
        gain = delta["value"]
        latency = statistics["added_ms"]["value"]
        record: dict[str, object] = {
            "setting": name,
            "config": asdict(settings),
            "queries": len(questions),
            "candidate_ids": {
                q.id: [units[hit.index].source_id for hit in candidates[q.id][:50]]
                for q in questions
            },
            "ndcg10": interval(quality, SEED),
            "delta_ndcg10": delta,
            "gate": isinstance(gain, float)
            and gain >= 0.03
            and isinstance(latency, float)
            and latency < 60,
            "timings": timings,
            **statistics,
        }
        profiles.append(record)
        del ranker
    return profiles


def encoder_screen(
    model: ScaleEncoder,
    questions: Sequence[Question],
    units: Sequence[Unit],
    candidates: Mapping[str, list[Hit]],
    variant: str,
) -> dict[str, object]:
    unique = sorted({hit.index for ranking in candidates.values() for hit in ranking[:50]})
    start = perf_counter()
    matrix = model.embed([units[index].index_text for index in unique])
    vectors = model.embed([question.text for question in questions], query=True)
    elapsed = perf_counter() - start
    position = {index: order for order, index in enumerate(unique)}
    observations = {}
    for question, vector in zip(questions, vectors, strict=True):
        pool = [hit.index for hit in candidates[question.id][:50]]
        scores = matrix[[position[index] for index in pool]] @ vector
        order = np.argsort(-scores, kind="stable")
        ranking = [Hit(pool[index], float(scores[index])) for index in order]
        observations[question.id] = retrieval_quality(question, ranking, units)
    metrics = {
        key: interval({qid: row[key] for qid, row in observations.items()}, SEED)
        for key in ("recall20", "recall8k", "ndcg10", "precision10")
    }
    return {
        "variant": variant,
        "cohort": "exposed pooled top 50",
        "queries": len(questions),
        "metrics": metrics,
        "per_query": observations,
        "pooled_units": len(unique),
        "embedding_elapsed_s": elapsed,
    }
