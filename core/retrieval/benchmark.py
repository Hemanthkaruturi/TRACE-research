from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from statistics import fmean, median
from time import perf_counter, process_time

from core.retrieval.corpus import Document, Question, Unit
from core.retrieval.scoring import Hit, diverse, ndcg, pack, rank_documents, recall

type Ranker = Callable[[str], list[Hit]]


@dataclass(frozen=True)
class Corpus:
    name: str
    label: str
    docs: list[Document]
    tokens: int
    dev: list[Question]
    test: list[Question]


def quality(row: dict[str, object], key: str = "r8k") -> float:
    value = row.get(key)
    return float(value) if isinstance(value, float | int) else 0.0


def change(candidate: dict[str, object], baseline: dict[str, object], key: str = "r20") -> str:
    return f"{100 * (quality(candidate, key) - quality(baseline, key)):+.1f} pp"


def percentile95(samples: Sequence[float]) -> float:
    if not samples:
        return 0.0
    ordered = sorted(samples)
    return ordered[((95 * len(ordered) + 99) // 100) - 1]


def serving_cost(cpu_seconds: float, count: int, rate: float) -> float:
    return cpu_seconds * rate * 1_000 / max(1, count)


@dataclass(frozen=True)
class IndexBuild:
    elapsed: float
    cpu: float
    bytes: int

    def __add__(self, other: "IndexBuild") -> "IndexBuild":
        return IndexBuild(
            self.elapsed + other.elapsed, self.cpu + other.cpu, self.bytes + other.bytes
        )


@dataclass(frozen=True)
class Comparison:
    dataset: str
    corpus: str
    split: str
    variant: str
    tokens: int
    documents: int
    units: int
    build: IndexBuild
    packing: str = "top"


@dataclass
class Measurements:
    rows: list[dict[str, object]] = field(default_factory=list)
    examples: list[dict[str, object]] = field(default_factory=list)
    failures: list[dict[str, object]] = field(default_factory=list)


def measure(
    run: Comparison,
    questions: Sequence[Question],
    units: Sequence[Unit],
    sources: Mapping[str, Document],
    rank: Ranker,
    rate: float,
    output: Measurements,
) -> dict[str, object]:
    times, cpu, qualities = [], 0.0, []
    checked, invalid, duplicates = 0, 0, 0
    examples: list[dict[str, object]] = []
    failures: list[dict[str, object]] = []
    for question in questions:
        begin, start_cpu = perf_counter(), process_time()
        hits = rank(question.text)
        if run.packing == "diverse":
            hits = diverse(hits, units)
        packed = {budget: pack(hits, units, budget, run.packing) for budget in (4000, 8000, 16000)}
        times.append((perf_counter() - begin) * 1000)
        cpu += process_time() - start_cpu
        cited = {hit.index for hit in hits}
        checked += len(cited)
        invalid += sum(
            not units[index].resolves(sources[units[index].source_id]) for index in cited
        )
        ranked = rank_documents(hits, units)
        packed_8k = packed[8000]
        duplicates += len(packed_8k) - len(
            {units[hit.index].evidence.strip().lower() for hit in packed_8k}
        )
        if question.gold:
            at20 = recall(ranked, question.gold, 20)
            qualities.append(
                (
                    at20,
                    recall(ranked, question.gold, 50),
                    recall(ranked, question.gold, 100),
                    ndcg(ranked, question.gold, 10),
                    *(
                        recall(rank_documents(packed[b], units), question.gold, 10000)
                        for b in (4000, 8000, 16000)
                    ),
                )
            )
            if at20 < 1 and len(failures) < 20:
                failures.append(
                    {
                        "dataset": run.dataset,
                        "corpus": run.corpus,
                        "split": run.split,
                        "variant": run.variant,
                        "question": question.id,
                        "recall_at20": at20,
                        "missing_at20": sorted(question.gold.difference(ranked[:20])),
                        "cause": "no candidates" if not hits else "gold source below rank 20",
                    }
                )
        if len(examples) < 3:
            for hit in packed_8k[:3]:
                unit = units[hit.index]
                examples.append(
                    {
                        "dataset": run.dataset,
                        "corpus": run.corpus,
                        "split": run.split,
                        "variant": run.variant,
                        "question": question.id,
                        "source_id": unit.source_id,
                        "start": unit.start,
                        "end": unit.end,
                        "version": unit.version,
                        "evidence": unit.evidence,
                        "valid": unit.resolves(sources[unit.source_id]),
                    }
                )
    values = [fmean(metric) for metric in zip(*qualities, strict=True)] if qualities else [None] * 7
    metrics = dict(zip(("r20", "r50", "r100", "ndcg10", "r4k", "r8k", "r16k"), values, strict=True))
    result: dict[str, object] = {
        "dataset": run.dataset,
        "corpus": run.corpus,
        "split": run.split,
        "variant": run.variant,
        "documents": run.documents,
        "units": run.units,
        "corpus_tokens": run.tokens,
        "queries": len(questions),
        "scorable": len(qualities),
        "no_gold_queries": len(questions) - len(qualities),
        **metrics,
        "p50_ms": median(times) if times else 0.0,
        "p95_ms": percentile95(times),
        "query_cpu_s": cpu,
        "queries_per_s": len(times) / max(1e-12, sum(times) / 1_000),
        "usd_per_1k_queries": serving_cost(cpu, len(questions), rate),
        "index_bytes": run.build.bytes,
        "index_wall_s": run.build.elapsed,
        "index_cpu_s": run.build.cpu,
        "index_documents_per_s": run.documents / max(1e-12, run.build.elapsed),
        "index_usd_per_1m_tokens": run.build.cpu * rate * 1_000_000 / max(1, run.tokens),
        "citations_checked": checked,
        "invalid_citations": invalid,
        "packed_duplicates": duplicates,
    }
    output.rows.append(result)
    output.examples.extend(examples)
    output.failures.extend(failures)
    return result
