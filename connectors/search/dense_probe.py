from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path

from config.sources import SEED, USD_PER_CPU_SECOND
from connectors.search.scale_models import ScaleEncoder, Vectors
from connectors.search.scale_reference import build_matrix, top_hits
from core.retrieval.corpus import Document, Offsets, Question, unitize
from core.retrieval.scale import ScaleMeasurements, evaluate, resource_metrics, summarize
from core.retrieval.scoring import Hit

FAILURES = (ValueError, RuntimeError, OSError, MemoryError)
# bge-micro's full input length, so a long title cannot push a passage's end off.
ENCODER_LIMIT = 512
# (passage tokens, unitizer prefix mode, label): "fields" prefixes title and source type.
PROBES = (
    (128, "fields", "title + source"),
    (256, "fields", "title + source"),
    (384, "fields", "title + source"),
    (256, "none", "title only, uncut"),
)


def dense_probes(
    docs: Sequence[Document],
    offsets: Offsets,
    questions: Sequence[Question],
    control: ScaleMeasurements,
    thirds: Mapping[str, str],
    encoder_with_cap: Callable[[int], ScaleEncoder],
    folder: Path,
    tokens: int,
) -> Iterator[dict[str, object]]:
    """bge-micro dense retrieval over re-unitized passages, compared with the RFC-0002
    setting (256 tokens, title only, cut at 272) on the original questions only."""
    sources = {doc.id: doc for doc in docs}
    for size, mode, prefix in PROBES:
        units = unitize(docs, offsets, size=size, card=mode)
        texts = [unit.index_text for unit in units]
        encoder = encoder_with_cap(ENCODER_LIMIT)
        name = f"dense probe / bge-micro, {size}-token passages, {prefix}"
        try:
            cut = encoder.cut(texts)
            matrix, build = build_matrix(texts, encoder, folder / f"probe-{size}-{mode}.npy")

            def rank(
                query: str, matrix: Vectors = matrix, model: ScaleEncoder = encoder
            ) -> list[Hit]:
                return top_hits(matrix, model.embed([query], query=True)[0])

            measured = evaluate(questions, units, sources, rank)
        except FAILURES as error:
            yield {
                "cohort": "10M / original",
                "tier": "10M",
                "question_set": "original",
                "variant": name,
                "failed": f"{type(error).__name__}: {error}",
            }
            continue
        summaries = summarize(measured, questions, SEED, control, thirds)
        yield {
            "cohort": "10M / original",
            "tier": "10M",
            "question_set": "original",
            "variant": name,
            "probe": {
                "passage_tokens": size,
                "prefix": prefix,
                "encoder_cap": encoder.cap,
                "passages": len(units),
                "passages_cut": cut,
            },
            "delta_basis": "dense / bge-micro (RFC-0002 setting)",
            "metrics": summaries["all"],
            "slices": summaries,
            "audit": dict(measured.audit),
            "per_query": measured.metrics,
            "resources": resource_metrics(measured, build, tokens, USD_PER_CPU_SECOND),
        }
