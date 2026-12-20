import logging
import platform
from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path
from time import perf_counter, process_time
from typing import cast

from threadpoolctl import threadpool_limits
from tokenizers import Tokenizer

from brief_track import run_product
from config.sources import (
    CPU_THREADS,
    ENCODER,
    EXCLUDED,
    ONYX,
    ORG,
    QUERY_SAMPLE,
    RERANKER,
    SEED,
    TIERS,
    USD_PER_CPU_SECOND,
    Release,
)
from confirmation_track import run_confirmation
from connectors.corpus.releases import documents, fetch, license_record, org_annotations, questions
from connectors.results.report import write_report
from connectors.search.experiments import diagnostics as run_diagnostics
from connectors.search.experiments import update_probe
from connectors.search.hierarchy import Hierarchy, Promotion
from connectors.search.lexical import Lexical
from connectors.search.models import CpuModel, Matrix, flat_search
from core.retrieval.benchmark import (
    Comparison,
    Corpus,
    IndexBuild,
    Measurements,
    Ranker,
    change,
    measure,
    quality,
)
from core.retrieval.corpus import (
    Document,
    Unit,
    make_tiers,
    select_pool,
    split_questions,
    unitize,
)
from core.retrieval.scoring import Hit, reciprocal_rank
from core.retrieval.stages import access_check, annotation_proxies, stage_status
from efficiency_track import run_efficiency
from entrypoints.cli.pilot import main
from main import run_scale

LOG = logging.getLogger(__name__)
CACHE = Path(".pilot-cache")


def _git_head() -> str | None:
    head = Path(".git/HEAD")
    if not head.is_file():
        return None
    value = head.read_text().strip()
    if not value.startswith("ref: "):
        return value
    ref = value.removeprefix("ref: ")
    loose = Path(".git") / ref
    if loose.is_file():
        return loose.read_text().strip()
    packed = Path(".git/packed-refs")
    if packed.is_file():
        for line in packed.read_text().splitlines():
            if line.endswith(f" {ref}"):
                return line.split()[0]
    return None


def org_annotation_probe() -> tuple[dict[str, object], dict[str, str]]:
    annotations = org_annotations(fetch(ORG, ORG.assets[0], CACHE), SEED)
    stats = annotation_proxies(annotations)
    exact = cast("dict[str, float]", stats["exact_clusters"])
    normalized = cast("dict[str, float]", stats["normalized_clusters"])
    return stats, {
        "E2": f"OrgForge regex proxy on {stats['documents']} documents: "
        f"date recall {quality(stats, 'date_recall'):.1%}, "
        f"actor recall {quality(stats, 'actor_recall'):.1%}. "
        "Published per-field teacher and distractor gates remain unverified.",
        "E4": f"OrgForge actor surface forms ({stats['actor_mentions']} mentions): "
        f"exact B-cubed F1 {exact['f1']:.3f}, normalized {normalized['f1']:.3f}. "
        "This checks observed casing variants. Natural aliases and over-merge remain open.",
    }


class Pilot:
    def __init__(self, directory: Path, tokenizer_path: Path, encoder: CpuModel) -> None:
        self.directory = directory
        self.raw_tokens = Tokenizer.from_file(str(tokenizer_path))
        self.raw_tokens.no_truncation()
        self.raw_tokens.no_padding()
        self.encoder = encoder
        self.run = Measurements()
        self.splits: dict[str, object] = {}
        self.stages: dict[str, str] = {}
        self.audit: dict[str, dict[str, object]] = {}
        self._index_number = 0
        self.packing = "top"
        self.keep_reranker = False

    def load(self, release: Release) -> list[Corpus]:
        org = release == ORG
        q_file, doc_file = release.assets[::-1] if org else release.assets
        q_rows = questions(fetch(release, q_file, CACHE), org=org)
        dev, test = split_questions(q_rows, SEED, QUERY_SAMPLE)
        required = frozenset(key for question in dev + test for key in question.gold)
        data_path = fetch(release, doc_file, CACHE)
        pool, missing = select_pool(
            documents(data_path, org=org), required, SEED, 16_000 if not org else 5_000
        )
        tiers = make_tiers(
            pool, required, (1_000_000,) if org else (*TIERS, 10_000_000), self.count_tokens
        )
        name = "OrgForge" if org else "EnterpriseRAG-Bench"
        self.splits[name] = {
            "dev": [q.id for q in dev],
            "test": [q.id for q in test],
            "missing_gold": sorted(missing),
            "tiers": {
                str(size): {"source_ids": [doc.id for doc in subset], "tokens": tokens}
                for size, (subset, tokens) in tiers.items()
            },
        }
        if not missing < required:
            raise ValueError(f"No published gold document IDs mapped to {name} sources")
        return [
            Corpus(name, f"{size // 1_000_000}M target", subset, tokens, dev, test)
            for size, (subset, tokens) in tiers.items()
        ]

    def count_tokens(self, text: str) -> int:
        return len(self.raw_tokens.encode(text, add_special_tokens=False).ids)

    def units(
        self, docs: list[Document], size: int = 256, structured: bool = False, card: str = "none"
    ) -> list[Unit]:
        return unitize(
            docs,
            lambda text: self.raw_tokens.encode(text, add_special_tokens=False).offsets,
            size,
            structured,
            card,
        )

    def lexical(self, units: Sequence[Unit]) -> tuple[Lexical, IndexBuild]:
        self._index_number += 1
        directory = self.directory / "indexes" / str(self._index_number)
        start, cpu = perf_counter(), process_time()
        index = Lexical(units, directory)
        return index, IndexBuild(perf_counter() - start, process_time() - cpu, index.bytes)

    @staticmethod
    def dense(units: Sequence[Unit], model: CpuModel) -> tuple[Matrix, IndexBuild]:
        start, cpu = perf_counter(), process_time()
        matrix = model.embed([unit.index_text for unit in units])
        return matrix, IndexBuild(perf_counter() - start, process_time() - cpu, matrix.nbytes)

    def compare(
        self,
        corpus: Corpus,
        name: str,
        units: Sequence[Unit],
        rank: Ranker,
        build: IndexBuild,
        split: str = "dev",
        packing: str = "top",
    ) -> dict[str, object]:
        LOG.info("%s %s %s: %s", corpus.name, corpus.label, split, name)
        group = corpus.dev if split == "dev" else corpus.test
        return measure(
            Comparison(
                corpus.name,
                corpus.label,
                split,
                name,
                corpus.tokens,
                len(corpus.docs),
                len(units),
                build,
                packing,
            ),
            group,
            units,
            {doc.id: doc for doc in corpus.docs},
            rank,
            USD_PER_CPU_SECOND,
            self.run,
        )

    def evaluate(
        self,
        corpus: Corpus,
        reranker: CpuModel | None = None,
        fp32: CpuModel | None = None,
        diagnostics: bool = False,
    ) -> None:
        units = self.units(corpus.docs)
        lexical, lex_build = self.lexical(units)
        if corpus.label == "10M target":
            self.compare(corpus, "BM25 scale check", units, lexical.rank, lex_build, "test")
            return
        LOG.info("Encoding %s %s: %s units", corpus.name, corpus.label, len(units))
        matrix, dense_build = self.dense(units, self.encoder)
        hybrid_build = lex_build + dense_build

        def dense(query: str) -> list[Hit]:
            return flat_search(matrix, self.encoder.embed([query])[0])

        def hybrid(query: str) -> list[Hit]:
            return reciprocal_rank(lexical.rank(query), dense(query))

        candidates = [
            ("BM25", lexical.rank, lex_build),
            ("dense INT8", dense, dense_build),
            ("hybrid RRF", hybrid, hybrid_build),
        ]
        development = [
            self.compare(corpus, label, units, rank, build) for label, rank, build in candidates
        ]
        start, cpu = perf_counter(), process_time()
        hierarchy = Hierarchy(matrix, SEED)
        hierarchy_build = hybrid_build + IndexBuild(
            perf_counter() - start, process_time() - cpu, hierarchy.bytes
        )

        def expand(query: str) -> list[Hit]:
            vector = self.encoder.embed([query])[0]
            direct = reciprocal_rank(lexical.rank(query), flat_search(matrix, vector))
            return hierarchy.expand(direct, vector)

        hierarchy_dev = self.compare(corpus, "hierarchy", units, expand, hierarchy_build)
        try:
            start, cpu = perf_counter(), process_time()
            promotion = Promotion([(q, expand(q.text)) for q in corpus.dev], units, SEED)
            promotion_build = hierarchy_build + IndexBuild(
                perf_counter() - start, process_time() - cpu, 0
            )

            def promote(query: str) -> list[Hit]:
                return promotion.rank(query, expand(query), units)

            promotion_dev = self.compare(
                corpus,
                "hierarchy + LambdaMART (training questions)",
                units,
                promote,
                promotion_build,
            )
            self.stages["E7"] = (
                f"Trained on {promotion.examples} query-unit pairs in the {corpus.name} "
                "development split. Read held-out results against the heuristic hierarchy. "
                "Teacher navigation and the full learning curve remain unverified."
            )
        except ValueError as error:
            LOG.warning("Promotion unavailable for %s: %s", corpus.name, error)
            promotion_dev = None
        if diagnostics:
            run_diagnostics(
                self, corpus, development[0], reranker, fp32, units, hybrid, hybrid_build
            )
        for label, rank, build in candidates:
            self.compare(corpus, label, units, rank, build, "test")
        hierarchy_test = self.compare(corpus, "hierarchy", units, expand, hierarchy_build, "test")
        if promotion_dev is not None:
            promoted = self.compare(
                corpus, "hierarchy + LambdaMART", units, promote, promotion_build, "test"
            )
            if diagnostics:
                self.stages["A6"] = (
                    f"Heuristic level expansion versus learned promotion: "
                    f"{change(hierarchy_test, promoted)} held-out recall@20."
                )
        if diagnostics and reranker is not None and self.keep_reranker:
            self.compare(
                corpus,
                "hybrid + selected top-50 rerank",
                units,
                lambda text: reranker.rerank(text, hybrid(text), units, 50),
                hybrid_build,
                "test",
                self.packing,
            )
        if diagnostics:
            best = max(range(4), key=lambda index: quality([*development, hierarchy_dev][index]))
            fitted = [*candidates, ("hierarchy", expand, hierarchy_build)][best]
            self.compare(
                corpus, f"selected: {fitted[0]}", units, fitted[1], fitted[2], "test", self.packing
            )
            self.stages["E6"] = (
                f"Two-level dense clustering against flat hybrid: "
                f"{change(hierarchy_dev, development[2])} development recall@20. "
                "Large-teacher decisions and lazy summaries are unverified."
            )
            self.stages["A1"] = (
                f"Removing clustered routing: {change(development[2], hierarchy_dev)} "
                "development recall@20."
            )
            self.stages["A5"] = (
                f"Removing dense from hybrid: {change(development[0], development[2])} "
                "development recall@20. Learned sparse was not evaluated."
            )
        source_map = {document.id: document for document in corpus.docs}
        self.audit[f"{corpus.name} {corpus.label}"] = access_check(
            corpus.test, source_map, units, hybrid
        )


def run(directory: Path) -> int:
    directory.mkdir(parents=True, exist_ok=False)
    licenses = [license_record(item, CACHE) for item in (ONYX, ENCODER)] + list(EXCLUDED)
    tokenizer = fetch(ENCODER, ENCODER.assets[0], CACHE)
    encoder = CpuModel(fetch(ENCODER, ENCODER.assets[1], CACHE), tokenizer, CPU_THREADS)
    fp32 = CpuModel(fetch(ENCODER, ENCODER.assets[2], CACHE), tokenizer, CPU_THREADS)
    reranker = None
    try:
        licenses.append(license_record(RERANKER, CACHE))
        reranker = CpuModel(
            fetch(RERANKER, RERANKER.assets[1], CACHE),
            fetch(RERANKER, RERANKER.assets[0], CACHE),
            CPU_THREADS,
        )
    except (OSError, ValueError, RuntimeError) as error:
        LOG.warning("Reranker unavailable: %s", error)
    metadata: dict[str, object] = {
        "hardware": platform.platform(),
        "threads": CPU_THREADS,
        "seed": SEED,
        "git_commit": _git_head(),
        "licenses": licenses,
        "cpu_provider": encoder.session.get_providers(),
        "dependency_versions": {
            name: version(name) for name in ("tantivy", "onnxruntime", "tokenizers", "lightgbm")
        },
        "usd_per_cpu_second": USD_PER_CPU_SECOND,
    }
    pilot = Pilot(directory, tokenizer, encoder)
    pilot.stages.update(
        {
            "B1": "Tantivy BM25 over cited units. See per-tier scores and the scale check.",
            "B2": "BGE Micro v2 with mean pooling and cosine. See INT8 and FP32 rows.",
            "B3": "Reciprocal rank fusion with a separately measured reranking screen.",
            "E5": "Lexical, dense and hybrid measured at laptop tiers. The three-way "
            "learned-sparse comparison and dense 10M protocol are unverified.",
        }
    )
    try:
        with threadpool_limits(limits=CPU_THREADS):
            LOG.info("Reading pinned EnterpriseRAG-Bench and selecting tiers")
            onyx = pilot.load(ONYX)
            for index, corpus in enumerate(onyx):
                pilot.evaluate(corpus, reranker, fp32, diagnostics=index == 0)
            metadata["update_probe"] = update_probe(pilot, onyx[0].docs)
            try:
                licenses.append(license_record(ORG, CACHE))
                LOG.info("Reading pinned OrgForge release")
                metadata["orgforge_annotation_proxies"], proxies = org_annotation_probe()
                pilot.stages.update(proxies)
                for corpus in pilot.load(ORG):
                    pilot.evaluate(corpus)
            except (OSError, ValueError, KeyError) as error:
                metadata["orgforge_failure"] = str(error)
                LOG.warning("OrgForge unavailable: %s", error)
        leaks = sum(cast("int", audit["leaks"]) for audit in pilot.audit.values())
        checks = sum(cast("int", row["query_personas"]) for row in pilot.audit.values())
        pilot.stages["E10"] = (
            f"{leaks} unauthorized units across {checks} "
            "held-out query-persona checks. See per-corpus timing and output counts."
        )
    finally:
        metadata["access"] = pilot.audit
        write_report(directory, pilot.run, metadata, pilot.splits, stage_status(pilot.stages))
    return int(leaks > 0 or any(row["invalid_citations"] for row in pilot.run.rows))


if __name__ == "__main__":
    raise SystemExit(
        main(
            run,
            lambda options: run_scale(options, _git_head()),
            lambda options: run_product(options, _git_head()),
            lambda options: (
                run_efficiency(options)
                if options.phase.startswith("equivalence")
                else run_confirmation(options, _git_head())
            ),
        )
    )
