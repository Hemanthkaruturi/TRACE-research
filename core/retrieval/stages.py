import re
from collections import Counter
from collections.abc import Mapping, Sequence
from statistics import fmean
from time import perf_counter

from core.retrieval.benchmark import Ranker, percentile95
from core.retrieval.corpus import Document, Question, Unit
from core.retrieval.scoring import allowed, pack, rank_documents, recall

STAGES = {
    "B1": "BM25",
    "B2": "Dense retrieval",
    "B3": "Hybrid and reranking",
    "B4": "Large teacher hierarchy",
    "E1": "Parsing and unitization",
    "E2": "Routing fields",
    "E3": "Gists",
    "E4": "Entity resolution",
    "E5": "First-stage retrieval",
    "E6": "Hierarchy",
    "E7": "Navigation and promotion",
    "E8": "Reranking",
    "E9": "Packing and citations",
    "E10": "Access control",
    "A1": "Without hierarchy",
    "A2": "Without routing cards",
    "A3": "Without gists",
    "A4": "Without entity resolution",
    "A5": "Without learned sparse or dense",
    "A6": "Heuristic navigation",
    "A7": "Without reranking",
    "A8": "Eager versus lazy summaries",
    "A9": "With and without distractor copies",
}


def annotation_proxies(rows: Sequence[tuple[str, str, tuple[str, ...]]]) -> dict[str, object]:
    mentions: list[tuple[str, str]] = []
    emitted = matched = dated = 0
    people_true = people_predicted = people_gold = 0
    for text, date, actors in rows:
        predicted_dates = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text))
        if date:
            dated += 1
            matched += date in predicted_dates
            emitted += len(predicted_dates)
        capitalization = {word.casefold() for word in re.findall(r"\b[A-Z][a-z]{2,}\b", text)}
        actor_names = {actor.casefold() for actor in actors}
        if actor_names:
            people_true += len(capitalization & actor_names)
            people_predicted += len(capitalization)
            people_gold += len(actor_names)
        for actor in actors:
            pattern = rf"(?<!\w){re.escape(actor)}(?!\w)"
            for spelling in re.findall(pattern, text, flags=re.IGNORECASE):
                mentions.append((actor, spelling))
    return {
        "documents": len(rows),
        "dated_documents": dated,
        "emitted_dates": emitted,
        "matched_date": matched,
        "date_recall": matched / max(1, dated),
        "date_precision": matched / max(1, emitted),
        "actor_recall": people_true / max(1, people_gold),
        "actor_precision": people_true / max(1, people_predicted),
        "actor_mentions": len(mentions),
        "exact_clusters": _clusters(mentions, normalized=False),
        "normalized_clusters": _clusters(mentions, normalized=True),
    }


def _clusters(mentions: Sequence[tuple[str, str]], normalized: bool) -> dict[str, float]:
    assigned = [(gold, surface.casefold() if normalized else surface) for gold, surface in mentions]
    cross = Counter(assigned)
    names = Counter(gold for gold, _ in assigned)
    clusters = Counter(cluster for _, cluster in assigned)
    precision = fmean(cross[item] / clusters[item[1]] for item in assigned) if assigned else 0.0
    recall_value = fmean(cross[item] / names[item[0]] for item in assigned) if assigned else 0.0
    f1 = 2 * precision * recall_value / (precision + recall_value) if precision else 0.0
    return {"precision": precision, "recall": recall_value, "f1": f1}


def access_check(
    questions: Sequence[Question],
    sources: Mapping[str, Document],
    units: Sequence[Unit],
    rank: Ranker,
) -> dict[str, object]:
    order = Counter(source.source for source in sources.values()).most_common(3)
    groups = {
        group: frozenset(source.id for source in sources.values() if source.source == group)
        for group, _ in order
    }
    timings, checked, leaks, eligible_recalls = [], 0, 0, []
    for question in questions:
        ranking = rank(question.text)
        for allowed_ids in groups.values():
            start = perf_counter()
            visible = allowed(ranking, units, allowed_ids)
            timings.append((perf_counter() - start) * 1000)
            result = pack(visible, units, 8000)
            checked += len(result)
            leaks += sum(units[hit.index].source_id not in allowed_ids for hit in result)
            gold = question.gold.intersection(allowed_ids)
            if gold:
                eligible_recalls.append(recall(rank_documents(result, units), gold, 10000))
    return {
        "personas": list(groups),
        "query_personas": len(timings),
        "units_returned": checked,
        "leaks": leaks,
        "filter_p95_ms": percentile95(timings),
        "eligible_r8k": fmean(eligible_recalls) if eligible_recalls else None,
    }


def stage_status(measured: Mapping[str, str]) -> dict[str, dict[str, str]]:
    blockers = {
        "B4": "The 122B teacher, reference GPU hardware and annotation were outside the pilot.",
        "E4": "The pilot did not verify a labeled set of natural aliases and entity clusters.",
        "A4": "The evaluated hierarchy did not use a validated entity-resolution component.",
        "A8": "The evaluated hierarchy does not generate group summaries on query.",
    }
    return {
        key: {
            "question": title,
            "status": "measured" if key in measured else "unverified",
            "outcome": measured.get(
                key, blockers.get(key, "The required comparison did not complete.")
            ),
        }
        for key, title in STAGES.items()
    }
