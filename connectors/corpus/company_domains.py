"""The company-document domains (spec 005 FR-1, FR-5, FR-6): EnterpriseRAG-Bench tiers from
the RFC-0002 reference run, and the Aster 7 v2.1 product-brief package. Both are read through
the upload path, both carry permissions for the access check, and both reuse their reviewed
paraphrases."""

import json
from pathlib import Path

from config.confirmation import ERB_BASELINE_RUN, ERB_REVIEWED_PARAPHRASES
from config.sources import ASTER7_V2_1, ONYX
from connectors.corpus.baseline import read_baseline, select_documents
from connectors.corpus.domain_sources import Domain, cleared, plain_document
from connectors.corpus.product_package import read_package
from connectors.corpus.releases import fetch, questions
from core.retrieval.domain_scoring import DomainQuestion, Gold
from core.retrieval.scale import partition

ERB = "onyx-dot-app/EnterpriseRAG-Bench"
ASTER = "Aster 7 v2.1"
WORDINGS = ("original", "paraphrase")


def accepted_rewrites(path: Path) -> dict[str, str]:
    """Rewrites a reviewer accepted (spec 003 FR-8); rejected and unreviewed ones do not count."""
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return {row["id"]: row["rewrite"] for row in rows if row["decision"] == "accept"}


def enterprise(tier: str, cache: Path, wording: str) -> Domain:
    """One RFC-0002 tier (10M or 20M) and its holdout questions; evidence is whole documents."""
    cleared(ERB)
    baseline = read_baseline(Path(ERB_BASELINE_RUN))
    domain = Domain(f"EnterpriseRAG-Bench {tier}", [], {}, [], permissions=True)
    found = select_documents(fetch(ONYX, ONYX.assets[1], cache), baseline.tiers[tier])
    for key in baseline.tiers[tier]:
        doc = found[key]
        if key in baseline.ambiguous:
            domain.documents_excluded[key] = "one ID names two documents"
            continue
        plain_document(doc.id, doc.title, doc.text, domain, source=doc.source)
    holdout = partition(questions(fetch(ONYX, ONYX.assets[0], cache)), baseline.exposed).holdout
    rewrites = accepted_rewrites(Path(ERB_REVIEWED_PARAPHRASES)) if wording == "paraphrase" else {}
    known = set(domain.blocks)
    for question in holdout:
        if question.gold & baseline.ambiguous:
            domain.excluded[question.id] = "evidence ambiguous"
        elif not question.gold <= known:
            domain.excluded[question.id] = "evidence missing"
        elif wording == "original" or question.id in rewrites:
            text = rewrites.get(question.id, question.text)
            gold = tuple(Gold(key) for key in sorted(question.gold))
            domain.questions.append(DomainQuestion(question.id, text, gold))
    return domain


def aster(root: Path, wording: str) -> Domain:
    """The package's answerable questions, scored by the spec 004 package scorer (anchors in
    any of the evidence files), so current recall, all values and contamination come too."""
    cleared(ASTER)
    package = read_package(root, ASTER7_V2_1)
    domain = Domain(ASTER, package.documents, package.blocks, [], permissions=True)
    domain.parse_failures.update(package.failures)
    for question in package.questions:
        if not question.answerable:
            domain.excluded[question.id] = "unanswerable"
            continue
        files = sorted({name for item in question.evidence for name in item.files})
        text = question.wording("question" if wording == "original" else "question_paraphrase")
        domain.questions.append(DomainQuestion(question.id, text, tuple(map(Gold, files))))
        domain.package_questions[question.id] = question
    return domain
