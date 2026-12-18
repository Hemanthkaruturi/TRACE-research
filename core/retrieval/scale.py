from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from statistics import fmean
from time import perf_counter, process_time
from typing import Literal, cast

import numpy as np
from numpy.typing import NDArray

from core.retrieval.benchmark import IndexBuild, Ranker, percentile95, serving_cost
from core.retrieval.corpus import Document, Question, Unit, stable_order
from core.retrieval.scoring import Hit, ndcg, pack, rank_documents, recall

type Statistic = Literal["mean", "p95"]


@dataclass(frozen=True)
class Cohort:
    exposed: list[Question]
    holdout: list[Question]


def drop_ambiguous(docs: Sequence[Document]) -> tuple[list[Document], frozenset[str]]:
    """Remove every document whose source ID the release assigns to more than one document.

    A citation to such an ID cannot be resolved to one source, so neither copy is kept.
    """
    counts = Counter(doc.id for doc in docs)
    ambiguous = frozenset(key for key, total in counts.items() if total > 1)
    return [doc for doc in docs if doc.id not in ambiguous], ambiguous


def without_sources(questions: Sequence[Question], ids: frozenset[str]) -> list[Question]:
    return [question for question in questions if not question.gold & ids]


def partition(questions: Sequence[Question], exposed_ids: Sequence[str]) -> Cohort:
    known = {question.id for question in questions}
    exposed = set(exposed_ids)
    if len(known) != len(questions) or len(exposed) != len(exposed_ids):
        raise ValueError("Duplicate question IDs in the corpus or pilot split")
    if not exposed or exposed == known or not exposed <= known:
        raise ValueError("The pilot split must identify a nonempty subset of the pinned questions")
    return Cohort(
        [question for question in questions if question.id in exposed],
        [question for question in questions if question.id not in exposed],
    )


def question_group(question: Question) -> tuple[str, int]:
    return question.category, min(len(question.gold), 2)


def teacher_panel(questions: Sequence[Question], seed: int, limit: int) -> list[Question]:
    groups: dict[tuple[str, int], list[Question]] = defaultdict(list)
    for question in sorted(questions, key=lambda item: stable_order(seed, item.id)):
        groups[question_group(question)].append(question)
    panel: list[Question] = []
    for rank in range(max((len(group) for group in groups.values()), default=0)):
        panel.extend(groups[key][rank] for key in sorted(groups) if rank < len(groups[key]))
        if len(panel) >= limit:
            break
    return panel[:limit]


def cohort_summary(questions: Sequence[Question], available: frozenset[str]) -> dict[str, object]:
    missing = set().union(*(question.gold - available for question in questions))
    return {
        "questions": len(questions),
        "labeled": sum(bool(question.gold) for question in questions),
        "unlabeled": sum(not question.gold for question in questions),
        "categories": dict(sorted(Counter(question.category for question in questions).items())),
        "document_counts": dict(
            sorted(Counter(len(question.gold) for question in questions).items())
        ),
        "matched_document_ids": len({key for q in questions for key in q.gold if key in available}),
        "unresolved_document_ids": sorted(missing),
    }


def _estimate(values: Sequence[float], statistic: Statistic) -> float:
    return fmean(values) if statistic == "mean" else percentile95(values)


def interval(
    values: Mapping[str, float],
    seed: int,
    repeat: int = 1000,
    statistic: Statistic = "mean",
    paired: Mapping[str, float] | None = None,
) -> dict[str, float | int | None]:
    if paired is not None and set(paired) != set(values):
        raise ValueError("Paired confidence intervals require identical question IDs")
    if not values:
        return {"n": 0, "value": None, "low": None, "high": None}
    if repeat < 40:
        raise ValueError("At least 40 bootstrap replicates are needed")
    keys = sorted(values)
    first = [values[key] for key in keys]
    second = [paired[key] for key in keys] if paired is not None else None
    picks = np.random.default_rng(seed).integers(0, len(keys), size=(repeat, len(keys)))
    tail = (95 * len(keys) + 99) // 100 - 1

    def sampled(series: list[float]) -> NDArray[np.float64]:
        matrix = np.asarray(series, dtype=np.float64)[picks]
        if statistic == "mean":
            return matrix.mean(axis=1, dtype=np.float64)
        return np.partition(matrix, tail, axis=1)[:, tail]

    estimates = sampled(first)
    if second is not None:
        estimates -= sampled(second)
    estimates.sort()
    point = _estimate(first, statistic)
    if second is not None:
        point -= _estimate(second, statistic)
    return {
        "n": len(keys),
        "value": point,
        "low": float(estimates[int(0.025 * (repeat - 1))]),
        "high": float(estimates[int(0.975 * (repeat - 1))]),
    }


def retrieval_quality(
    question: Question, ranking: Sequence[Hit], units: Sequence[Unit]
) -> dict[str, float]:
    if not question.gold:
        return {}
    sources = rank_documents(ranking, units)
    at_budget = rank_documents(pack(ranking, units, 8000), units)
    return {
        "recall20": recall(sources, question.gold, 20),
        "recall50": recall(sources, question.gold, 50),
        "recall100": recall(sources, question.gold, 100),
        "recall8k": recall(at_budget, question.gold, len(at_budget)),
        "ndcg10": ndcg(sources, question.gold, 10),
        "precision10": len(question.gold.intersection(sources[:10])) / 10,
    }


@dataclass
class ScaleMeasurements:
    metrics: dict[str, dict[str, float]] = field(default_factory=dict)
    examples: list[dict[str, object]] = field(default_factory=list)
    audit: Counter[str] = field(default_factory=Counter)
    candidates: dict[str, list[Hit]] = field(default_factory=dict)


def persona_groups(docs: Mapping[str, Document]) -> list[str]:
    """The three largest sources, each standing for a persona allowed to see only it."""
    return [group for group, _ in Counter(doc.source for doc in docs.values()).most_common(3)]


def audit_hits(
    hits: Sequence[Hit],
    units: Sequence[Unit],
    docs: Mapping[str, Document],
    groups: Sequence[str],
    audited: set[int],
    audit: Counter[str],
) -> None:
    """Check each newly returned unit's citation, and that every persona's packed results
    hold only units it may see."""
    for hit in hits:
        if hit.index in audited:
            continue
        audited.add(hit.index)
        unit = units[hit.index]
        audit["unique_unit_citations_checked"] += 1
        audit["invalid_citations"] += not unit.resolves(docs[unit.source_id])
    for group in groups:
        visible = [hit for hit in hits if docs[units[hit.index].source_id].source == group]
        returned = pack(visible, units, 8000)
        audit["query_personas"] += 1
        audit["returned_units"] += len(returned)
        audit["unauthorized_units"] += sum(
            docs[units[hit.index].source_id].source != group for hit in returned
        )


def evaluate(
    questions: Sequence[Question],
    units: Sequence[Unit],
    docs: Mapping[str, Document],
    rank: Ranker,
    panel_ids: frozenset[str] = frozenset(),
) -> ScaleMeasurements:
    result = ScaleMeasurements()
    groups = persona_groups(docs)
    audited: set[int] = set()
    for question in questions:
        begin, cpu = perf_counter(), process_time()
        hits = rank(question.text)
        packed = pack(hits, units, 8000)
        metrics = {
            "wall_ms": (perf_counter() - begin) * 1000,
            "cpu_s": process_time() - cpu,
        }
        metrics.update(retrieval_quality(question, hits, units))
        result.metrics[question.id] = metrics
        if question.id in panel_ids:
            result.candidates[question.id] = packed
        audit_hits(hits, units, docs, groups, audited, result.audit)
        if len(result.examples) < 6 and packed:
            unit = units[packed[0].index]
            result.examples.append(
                {
                    "question_id": question.id,
                    "source_id": unit.source_id,
                    "start": unit.start,
                    "end": unit.end,
                    "version": unit.version,
                    "evidence": unit.evidence,
                }
            )
    return result


def summarize(
    observations: ScaleMeasurements,
    questions: Sequence[Question],
    seed: int,
    baseline: ScaleMeasurements | None = None,
    thirds: Mapping[str, str] | None = None,
) -> dict[str, object]:
    summaries: dict[str, object] = {}
    groups = {"all": list(questions)}
    for question in questions:
        category, count = question_group(question)
        groups.setdefault(f"type/{category}", []).append(question)
        groups.setdefault(f"evidence/{count if count < 2 else '2+'}", []).append(question)
        if thirds is not None and question.id in thirds:
            groups.setdefault(f"overlap/{thirds[question.id]}", []).append(question)
    for group, items in groups.items():
        ids = {question.id for question in items}
        metrics: dict[str, object] = {}
        for name in (
            "recall20",
            "recall50",
            "recall100",
            "recall8k",
            "ndcg10",
            "precision10",
            "wall_ms",
        ):
            measured = {
                key: row[name]
                for key, row in observations.metrics.items()
                if key in ids and name in row
            }
            statistic: Statistic = "p95" if name == "wall_ms" else "mean"
            metrics[name] = interval(measured, seed, statistic=statistic)
            if baseline is not None:
                original = {key: baseline.metrics[key][name] for key in measured}
                metrics[f"delta_{name}"] = interval(
                    measured, seed, statistic=statistic, paired=original
                )
        summaries[group] = metrics
    return summaries


def resource_metrics(
    measured: ScaleMeasurements, build: IndexBuild, tokens: int, rate: float
) -> dict[str, float | int]:
    seconds = sum(row["cpu_s"] for row in measured.metrics.values())
    return {
        "cpu_seconds": seconds,
        "index_bytes": build.bytes,
        "build_elapsed_s": build.elapsed,
        "build_cpu_s": build.cpu,
        "index_usd_per_1m_tokens": build.cpu * rate * 1e6 / max(1, tokens),
        "usd_per_1k_queries": serving_cost(seconds, len(measured.metrics), rate),
    }


def paired_difference(
    changed: Mapping[str, float], original: Mapping[str, float], seed: int
) -> dict[str, float | int | None]:
    """Mean of changed minus original over the question IDs both sets measured."""
    shared = sorted(changed.keys() & original.keys())
    return interval(
        {key: changed[key] for key in shared},
        seed,
        paired={key: original[key] for key in shared},
    )


def reranker_rule(
    corrected: ScaleMeasurements, source: ScaleMeasurements, seed: int
) -> dict[str, object]:
    """RFC-0003 §4: at least 3 nDCG@10 points over the input ranking and under 60 ms added p95."""
    gain = paired_difference(
        {k: v["ndcg10"] for k, v in corrected.metrics.items() if "ndcg10" in v},
        {k: v["ndcg10"] for k, v in source.metrics.items() if "ndcg10" in v},
        seed,
    )
    added = percentile95([v["wall_ms"] for v in corrected.metrics.values()]) - percentile95(
        [v["wall_ms"] for v in source.metrics.values()]
    )
    value = cast("float", gain["value"])
    return {"ndcg10_gain": gain, "added_p95_ms": added, "kept": value >= 0.03 and added < 60}


def fixes_outcome(rows: Sequence[Mapping[str, object]]) -> tuple[str, str]:
    """Stage status for a finished run; an audit failure fails the whole run."""
    for row in rows:
        audit = cast("dict[str, int]", row.get("audit", {}))
        if audit.get("invalid_citations") or audit.get("unauthorized_units"):
            raise ValueError(
                f"Citation or access audit failed for {row['cohort']} {row['variant']}"
            )
    failed = [f"{row['cohort']} {row['variant']}" for row in rows if "failed" in row]
    if failed:
        return "incomplete", "Failed cells: " + ", ".join(failed)
    return "measured", "Measured every 10M and 20M cell."


def reviewed_subsets(
    rows: Sequence[Mapping[str, object]],
    accepted: frozenset[str],
    rejected: frozenset[str],
    seed: int,
) -> list[dict[str, object]]:
    """Paraphrased results on the rewrites accepted in review, and on the unreviewed rest
    (spec 003 FR-8). Rejected rewrites are in neither."""
    measured = {
        (row["tier"], row["question_set"], row["variant"]): cast(
            "dict[str, dict[str, float]]", row["per_query"]
        )
        for row in rows
        if "per_query" in row
    }
    subsets: list[dict[str, object]] = []
    for (tier, question_set, variant), per_query in measured.items():
        if question_set != "paraphrased":
            continue
        original = measured.get((tier, "original", variant), {})
        bm25 = measured.get((tier, "paraphrased", "BM25"), {})
        for label in ("accepted", "unreviewed"):
            ids = [
                qid
                for qid in per_query
                if (qid in accepted) == (label == "accepted") and qid not in rejected
            ]
            entry: dict[str, object] = {"tier": tier, "variant": variant, "subset": label}
            entry["n"] = len(ids)
            differences: dict[str, dict[str, object]] = {"minus_original": {}, "minus_bm25": {}}
            for metric in ("recall8k", "ndcg10"):
                values = {qid: per_query[qid][metric] for qid in ids if metric in per_query[qid]}
                entry[metric] = interval(values, seed)
                for name, other in (("minus_original", original), ("minus_bm25", bm25)):
                    paired = {qid: other[qid][metric] for qid in values if qid in other}
                    differences[name][metric] = paired_difference(values, paired, seed)
            subsets.append(entry | differences)
    return subsets
