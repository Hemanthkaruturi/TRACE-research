"""Downloads for the cross-domain confirmation, refused for anything the licence register does
not clear (spec 005 FR-13)."""

import json
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from unicodedata import normalize
from urllib.parse import urlsplit
from zipfile import ZipFile

from config.confirmation import CORPUS_TOKEN_LIMITS, QUESTION_SAMPLE, SEED
from config.domains import LEGALBENCH_ARCHIVE, LEGALBENCH_SOURCES, REGISTER, DomainSource
from connectors.corpus.releases import download, rows
from connectors.corpus.web_text import PlainText, plain_text
from core.retrieval.corpus import Block, Document, stable_order
from core.retrieval.domain_scoring import DomainQuestion, Gold
from core.retrieval.product_brief import PackageQuestion


def cleared(name: str, pinned: bool = True) -> DomainSource:
    """The register entry for name, if it may be downloaded; otherwise ValueError. pinned=False
    is for the SEC draw, which downloads the index the pin is drawn from."""
    entry = next((source for source in REGISTER if source.name == name), None)
    if entry is None:
        raise ValueError(f"{name} is not in the licence register")
    if entry.verdict != "usable":
        raise ValueError(f"{name} is {entry.verdict} in the licence register: {entry.reason}")
    if pinned and not entry.revision:
        raise ValueError(f"{name} has no pinned revision in the licence register")
    return entry


def fetch_source(name: str, asset: str, cache: Path, headers: dict[str, str] | None = None) -> Path:
    """A Hugging Face dataset file at the pinned revision, or, for a source pinned by checksums,
    the asset URL, verified against its sha256."""
    entry = cleared(name)
    pinned = dict(entry.assets)
    if pinned:
        if asset not in pinned:
            raise ValueError(f"{asset} is not a pinned asset of {name}")
        file_name = Path(urlsplit(asset).path).name
        target = cache / "domains" / sha256(asset.encode()).hexdigest()[:16] / file_name
        if not target.is_file():
            download(asset, target, headers)
        digest = sha256(target.read_bytes()).hexdigest()
        if digest != pinned[asset]:
            target.unlink()
            raise ValueError(f"{asset} does not match its pinned sha256")
        return target
    target = cache / entry.name / entry.revision / asset
    if target.is_file():
        return target
    base = f"https://huggingface.co/datasets/{entry.name}/resolve/{entry.revision}"
    return download(f"{base}/{asset}?download=true", target, headers)


@dataclass
class Domain:
    """One dataset read through the upload path: documents with their parsed blocks, and its
    questions, with every question left out and why (spec 005 FR-5, eval E16)."""

    name: str
    documents: list[Document]
    blocks: dict[str, list[Block]]
    questions: list[DomainQuestion]
    excluded: dict[str, str] = field(default_factory=dict)
    parse_failures: Counter[str] = field(default_factory=Counter)
    # Documents left out before indexing, with the reason (licence, not published).
    documents_excluded: dict[str, str] = field(default_factory=dict)
    # Documents belong to permission groups (their source), so the access check applies.
    permissions: bool = False
    # Product-brief questions, scored by the spec 004 package scorer instead of spans.
    package_questions: dict[str, PackageQuestion] = field(default_factory=dict)
    # A corpus cut to a token limit: the limit and the full corpus's passage count.
    subsample: dict[str, int] = field(default_factory=dict)


def sampled(questions: list[DomainQuestion], limit: int = QUESTION_SAMPLE) -> list[DomainQuestion]:
    """At most limit questions, the same ones on every run (seeded order by question ID)."""
    ordered = sorted(questions, key=lambda question: stable_order(SEED, question.id))
    return sorted(ordered[:limit], key=lambda question: question.id)


def plain_document(
    doc_id: str, title: str, raw: str, domain: Domain, source: str = ""
) -> PlainText:
    """A text document split at blank lines; source is its origin (a connector, a file type),
    which the access check groups by, and defaults to the domain."""
    parsed = plain_text(raw)
    domain.documents.append(Document(doc_id, title, source or domain.name, parsed.text))
    domain.blocks[doc_id] = parsed.blocks
    return parsed


def kept_passages(
    passages: Mapping[str, str], gold: set[str], limit: int, tokens: Callable[[str], int]
) -> set[str]:
    """Every gold passage, then seeded distractors until the corpus holds limit tokens (FR-5,
    amended 2026-12-19: BEIR NQ is subsampled to the size of EnterpriseRAG-Bench 20M)."""
    kept = set(gold)
    total = sum(tokens(passages[key]) for key in kept)
    for key in sorted(passages.keys() - kept, key=lambda key: stable_order(SEED, f"corpus:{key}")):
        if total >= limit:
            break
        kept.add(key)
        total += tokens(passages[key])
    return kept


def beir(name: str, cache: Path, tokens: Callable[[str], int] | None = None) -> Domain:
    """A BEIR dataset: passages with their title field (empty stays empty, FR-2), the test
    queries, and qrels above zero as whole-passage evidence. A dataset with a corpus limit
    keeps the sampled questions' evidence and seeded distractors; tokens counts a passage."""
    domain = Domain(name, [], {}, [])
    corpus = fetch_source(name, "corpus/corpus-00000-of-00001.parquet", cache)
    passages = {
        str(row["_id"]): (str(row["title"] or ""), str(row["text"] or ""))
        for row in rows(corpus, ["_id", "title", "text"])
    }
    known = set(passages)
    texts = {
        str(row["_id"]): str(row["text"])
        for row in rows(fetch_source(name, "queries/queries-00000-of-00001.parquet", cache))
    }
    gold: dict[str, list[Gold]] = {}
    qrels = fetch_source(f"{name}-qrels", "test.tsv", cache).read_text().splitlines()[1:]
    for line in qrels:
        query, passage, grade = line.split("\t")
        if int(grade) > 0:
            gold.setdefault(query, []).append(Gold(passage))
    for query, items in gold.items():
        kept = tuple(item for item in items if item.document in known)
        if query not in texts or not kept:
            domain.excluded[query] = "no query text" if query not in texts else "evidence missing"
            continue
        own = query if query in known else None
        domain.questions.append(DomainQuestion(query, texts[query], kept, own))
    domain.questions = sampled(domain.questions)
    keep = known
    if name in CORPUS_TOKEN_LIMITS:
        if tokens is None:
            raise ValueError(f"{name} is subsampled and needs a token counter")
        gold_ids = {g.document for q in domain.questions for g in q.gold}
        texts_only = {key: text for key, (_, text) in passages.items()}
        keep = kept_passages(texts_only, gold_ids, CORPUS_TOKEN_LIMITS[name], tokens)
        domain.subsample = {"limit_tokens": CORPUS_TOKEN_LIMITS[name], "of": len(passages)}
    for key, (title, text) in passages.items():
        if key in keep:
            plain_document(key, title, text, domain)
    return domain


def legalbench(root: Path, sources: tuple[str, ...]) -> Domain:
    """LegalBench-RAG from its unpacked archive: corpus/<source>/... text files and
    benchmarks/<source>.json, for the cleared sources only; snippet spans are mapped onto the
    parsed text."""
    domain = Domain("LegalBench-RAG", [], {}, [])
    parsed: dict[str, PlainText] = {}
    for source in sources:
        for path in sorted((root / "corpus" / source).rglob("*.txt")):
            # The benchmark and the archive spell some accented names in different Unicode forms.
            doc_id = normalize("NFC", path.relative_to(root / "corpus").as_posix())
            raw = path.read_text(encoding="utf-8", errors="replace")
            parsed[doc_id] = plain_document(doc_id, path.name, raw, domain)
        tests = json.loads((root / "benchmarks" / f"{source}.json").read_text())["tests"]
        for number, test in enumerate(tests):
            qid = f"{source}-{number:05d}"
            gold = []
            for snippet in test["snippets"]:
                document = normalize("NFC", snippet["file_path"])
                text = parsed.get(document)
                if text is None:
                    continue
                start, end = snippet["span"]
                gold.append(Gold(document, text.at(start), text.at(max(start, end - 1)) + 1))
            if len(gold) < len(test["snippets"]):
                domain.excluded[qid] = "evidence missing"
                continue
            domain.questions.append(DomainQuestion(qid, test["query"], tuple(gold)))
    domain.questions = sampled(domain.questions)
    return domain


def legalbench_archive(cache: Path) -> Domain:
    """The legal domain: the cleared LegalBench-RAG sources from the pinned archive, unpacked
    once next to it."""
    archives = {fetch_source(name, LEGALBENCH_ARCHIVE, cache) for name in LEGALBENCH_SOURCES}
    (archive,) = archives
    root = archive.parent / "unpacked"
    if not root.is_dir():
        with ZipFile(archive) as packed:
            # extractall drops absolute paths and ".." parts, so members stay under root.
            packed.extractall(root.with_suffix(".partial"))
        root.with_suffix(".partial").rename(root)
    return legalbench(root, tuple(LEGALBENCH_SOURCES.values()))
