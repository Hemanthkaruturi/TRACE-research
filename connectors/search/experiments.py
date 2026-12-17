from collections.abc import Sequence
from dataclasses import replace
from time import perf_counter
from typing import Protocol

from config.sources import SEED
from connectors.search.lexical import Lexical
from connectors.search.models import CpuModel, Matrix, flat_search
from core.retrieval.benchmark import Corpus, IndexBuild, Ranker, change, percentile95, quality
from core.retrieval.corpus import Document, Unit, inject_copies, stable_order
from core.retrieval.scoring import Hit


class DiagnosticPilot(Protocol):
    stages: dict[str, str]
    packing: str
    keep_reranker: bool

    def units(
        self, docs: list[Document], size: int = 256, structured: bool = False, card: str = "none"
    ) -> list[Unit]: ...

    def lexical(self, units: Sequence[Unit]) -> tuple[Lexical, IndexBuild]: ...

    def dense(self, units: Sequence[Unit], model: CpuModel) -> tuple[Matrix, IndexBuild]: ...

    def compare(
        self,
        corpus: Corpus,
        name: str,
        units: Sequence[Unit],
        rank: Ranker,
        build: IndexBuild,
        split: str = "dev",
        packing: str = "top",
    ) -> dict[str, object]: ...

    def count_tokens(self, text: str) -> int: ...


def update_probe(pilot: DiagnosticPilot, docs: list[Document]) -> dict[str, float | int]:
    selected = sorted(docs, key=lambda source: stable_order(SEED + 2, source.id))
    changed = selected[: max(1, round(len(selected) * 0.05))]
    originals = {unit.source_id: unit for unit in pilot.units(changed)}
    start = perf_counter()
    replacements = {
        source.id: replace(source, text=f"freshnessprobetoken{index}\n\n{source.text}")
        for index, source in enumerate(changed)
    }
    units = pilot.units([replacements.get(doc.id, doc) for doc in docs])
    lexical, built = pilot.lexical(units)
    freshness = perf_counter() - start
    fresh = 0
    for index, source in enumerate(changed):
        hits = lexical.rank(f"freshnessprobetoken{index}", limit=1)
        if hits and units[hits[0].index].resolves(replacements[source.id]):
            fresh += 1
    return {
        "documents_changed": len(changed),
        "documents_total": len(docs),
        "latency_to_searchable_seconds": freshness,
        "index_build_seconds": built.elapsed,
        "replacements_retrieved": fresh,
        "old_spans_rejected": sum(
            not source.resolves(replacements[key]) for key, source in originals.items()
        ),
    }


def diagnostics(
    pilot: DiagnosticPilot,
    corpus: Corpus,
    baseline: dict[str, object],
    reranker: CpuModel | None,
    fp32: CpuModel | None,
    units: list[Unit],
    hybrid: Ranker,
    hybrid_build: IndexBuild,
) -> None:
    probes = {}
    for label, size, structured, card in (
        ("BM25 512", 512, False, "none"),
        ("BM25 structured", 256, True, "none"),
        ("BM25 routing fields", 256, False, "fields"),
        ("BM25 extractive lead", 256, False, "gist"),
    ):
        candidate_units = pilot.units(corpus.docs, size, structured, card)
        index, build = pilot.lexical(candidate_units)
        probes[label] = pilot.compare(corpus, label, candidate_units, index.rank, build)
    pilot.stages["E1"] = (
        f"Versus fixed 256-token BM25, fixed 512: {change(probes['BM25 512'], baseline)}. "
        f"Structure-aware: {change(probes['BM25 structured'], baseline)} recall@20. "
        "Fixed wordpiece boundaries can split a literal term. Preparsed text only. "
        "Raw file parser failures and gold span coverage are unverified."
    )
    fields = change(probes["BM25 routing fields"], baseline)
    gist = change(probes["BM25 extractive lead"], baseline)
    pilot.stages["E2"] = (
        f"Title and provided source metadata: {fields} recall@20. "
        "No verified labels for extracted entities or topics."
    )
    pilot.stages["E3"] = (
        f"Extractive 64-token leads: {gist} recall@20 against BM25 units. "
        "Source spans are copied verbatim. Generative faithfulness is unverified."
    )
    pilot.stages["A2"] = f"Raw units versus fields: inverse of the {fields} BM25 proxy."
    pilot.stages["A3"] = (
        f"Fields-only versus extractive leads: "
        f"{change(probes['BM25 routing fields'], probes['BM25 extractive lead'])} "
        "recall@20. This compares the indexed document representations."
    )
    noisy = inject_copies(corpus.docs, SEED)
    noisy_units = pilot.units(noisy)
    noisy_index, noisy_build = pilot.lexical(noisy_units)
    noisy_corpus = replace(
        corpus,
        docs=noisy,
        label=f"{corpus.label} with copies",
        tokens=corpus.tokens
        + sum(pilot.count_tokens(doc.text) for doc in noisy[len(corpus.docs) :]),
    )
    noise = pilot.compare(
        noisy_corpus, "BM25 + distractor copies", noisy_units, noisy_index.rank, noisy_build
    )
    pilot.stages["A9"] = (
        f"{len(noisy) - len(corpus.docs)} synthetic duplicate or archived copies: "
        f"{change(noise, baseline)} BM25 recall@20. Unrelated and OCR noise are unverified."
    )
    if fp32 is not None:
        matrix, build = pilot.dense(units, fp32)
        pilot.compare(
            corpus,
            "dense FP32",
            units,
            lambda text: flat_search(matrix, fp32.embed([text])[0]),
            build,
        )
    packing = {
        strategy: pilot.compare(
            corpus,
            f"hybrid + {strategy} packing",
            units,
            hybrid,
            hybrid_build,
            packing=strategy,
        )
        for strategy in ("top", "dedup", "diverse")
    }
    best = max(
        packing,
        key=lambda strategy: (
            quality(packing[strategy]),
            -quality(packing[strategy], "p95_ms"),
        ),
    )
    pilot.stages["E9"] = (
        f"Development packing winner at 8K: {best}. Compared top score, exact dedup, "
        "and diversity at 4K, 8K and 16K. Answer accuracy is unverified."
    )
    pilot.packing = best
    if reranker is None:
        return
    deltas = []
    for size in (20, 50, 100):
        elapsed: list[float] = []

        def rerank(query: str, limit: int = size, samples: list[float] = elapsed) -> list[Hit]:
            hits = hybrid(query)
            start = perf_counter()
            result = reranker.rerank(query, hits, units, limit)
            samples.append((perf_counter() - start) * 1000)
            return result

        row = pilot.compare(corpus, f"hybrid + rerank top-{size}", units, rerank, hybrid_build)
        row["added_rerank_p95_ms"] = percentile95(elapsed)
        deltas.append((size, row))
    top50 = deltas[1][1]
    delta = change(top50, packing["top"], "ndcg10")
    added = quality(top50, "added_rerank_p95_ms")
    passed = quality(top50, "ndcg10") - quality(packing["top"], "ndcg10") >= 0.03 and added < 60
    pilot.keep_reranker = passed
    pilot.stages["E8"] = (
        f"INT8 reranker top-50: {delta} nDCG@10 and {added:.1f} ms added p95. "
        f"Pilot screen {'passed' if passed else 'failed'}. Top-20 and top-100 are in the run data."
    )
    pilot.stages["A7"] = (
        f"Turning off top-50 reranking changes nDCG@10 by "
        f"{change(packing['top'], top50, 'ndcg10')} on development questions."
    )
