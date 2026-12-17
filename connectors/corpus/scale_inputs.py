from hashlib import sha256
from pathlib import Path

import httpx

from config.scale_sources import PUBLISHERS, PublisherEvidence
from config.sources import Release
from connectors.corpus.releases import fetch, license_record, questions, rows
from connectors.results.scale_report import read_pilot_split, write_text
from core.retrieval.scale import Cohort, cohort_summary, partition


def benchmark_cohorts(
    pilot_splits: Path, question_file: Path, document_file: Path
) -> tuple[Cohort, dict[str, dict[str, object]], list[str]]:
    all_questions = questions(question_file)
    cohort = partition(all_questions, read_pilot_split(pilot_splits))
    if (len(cohort.exposed), len(cohort.holdout)) != (100, 400):
        raise ValueError("The pinned scale benchmark expects 100 exposed and 400 unseen questions")
    remaining = set().union(*(question.gold for question in all_questions))
    mapped: set[str] = set()
    for row in rows(document_file, ["doc_id"]):
        doc_id = row["doc_id"]
        if isinstance(doc_id, str) and doc_id in remaining:
            mapped.add(doc_id)
            remaining.remove(doc_id)
        if not remaining:
            break
    summary = {
        label: cohort_summary(group, frozenset(mapped))
        for label, group in (("original sample", cohort.exposed), ("fresh holdout", cohort.holdout))
    }
    return cohort, summary, sorted(remaining)


def _evidence(url: str, path: Path) -> str:
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        with httpx.Client(timeout=30, follow_redirects=True) as client:
            response = client.get(url)
            response.raise_for_status()
        write_text(path, response.text)
    return path.read_text()


def scale_license(release: Release, cache: Path) -> dict[str, str]:
    publisher = PUBLISHERS.get(release.name)
    if publisher is None:
        return license_record(release, cache)
    return _publisher_license(publisher, cache)


def _publisher_license(publisher: PublisherEvidence, cache: Path) -> dict[str, str]:
    release = publisher.model
    card = fetch(release, "README.md", cache).read_text()
    if "license: apache-2.0" not in card.lower():
        raise ValueError(f"The pinned artifact does not declare Apache-2.0: {release.name}")
    folder = cache / release.name / release.revision
    authority = _evidence(publisher.authority_url, folder / "publisher-release-evidence.txt")
    if publisher.authority_model.casefold() not in (authority + publisher.authority_url).casefold():
        raise ValueError(f"Publisher evidence does not identify {publisher.authority_model}")
    if "apache 2.0" not in authority.lower() and "apache-2.0" not in authority.lower():
        raise ValueError(f"Publisher does not confirm the terms for {release.name}")
    terms = _evidence(publisher.terms_url, folder / "publisher-license-terms.txt")
    if "Apache License" not in terms or "Version 2.0" not in terms:
        raise ValueError(f"Invalid license terms for {release.name}")
    return {
        "name": release.name,
        "revision": release.revision,
        "license": release.license,
        "decision": "accepted with publisher evidence",
        "source": f"{release.base}/README.md",
        "publisher_evidence": publisher.authority_url,
        "terms_publisher": publisher.terms_published_by,
        "license_source": publisher.terms_url,
        "license_sha256": sha256(terms.encode()).hexdigest(),
        "publisher_evidence_sha256": sha256(authority.encode()).hexdigest(),
    }
