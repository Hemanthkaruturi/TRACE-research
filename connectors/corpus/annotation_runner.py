import json
import re
from pathlib import Path
from typing import cast

import httpx

from config.scale_sources import GLINER
from config.sources import CPU_THREADS, ORG, SEED, Release
from connectors.corpus.raw_files import raw_fixtures
from connectors.corpus.releases import fetch, org_annotations, rows
from connectors.corpus.scale_inputs import scale_license
from connectors.results.scale_report import ScaleRun, write_jsonl
from connectors.search.scale_models import GLiNER
from core.retrieval.annotations import (
    alias_labels,
    alias_scores,
    date_scores,
    orgforge_questions,
    parse_dates,
)
from core.retrieval.scale import interval

CACHE = Path(".pilot-cache")
Annotations = list[tuple[str, str, tuple[str, ...]]]


def register(run: ScaleRun, release: Release) -> None:
    licenses = cast("list[dict[str, str]]", run.payload.setdefault("licenses", []))
    licenses.append(scale_license(release, CACHE))


def annotate(run: ScaleRun) -> None:
    register(run, ORG)
    org_path = fetch(ORG, ORG.assets[0], CACHE)
    annotations = org_annotations(org_path, SEED)
    _dates_and_aliases(run, annotations)
    _orgforge(run, org_path)
    _gliner(run, annotations)


def _dates_and_aliases(run: ScaleRun, annotations: Annotations) -> None:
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


def _orgforge(run: ScaleRun, org_path: Path) -> None:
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


def _gliner(run: ScaleRun, annotations: Annotations) -> None:
    try:
        register(run, GLINER)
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
