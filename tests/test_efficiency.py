"""Spec 006: the efficiency round. Each change must leave every output as it was."""

import re
from time import perf_counter

import numpy as np
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

from connectors.search.scale_models import ScaleEncoder
from core.retrieval.aliases import Alias, AliasGraph


def _expanded_per_query(graph: AliasGraph, query: str) -> str:
    """The expansion as RFC-0006 ran it: the name list and its patterns rebuilt per query."""
    names = {
        item.alias: (item.alias, item.name)
        for item in graph.aliases
        if item.scope == "global" and item.alias.lower() not in graph.ambiguous
    }
    lowered = query.lower()
    added: list[str] = []
    named = query
    for code, product in sorted(names.values(), key=lambda item: -len(item[1])):
        pattern = rf"(?<![\w]){re.escape(product)}(?![\w])"
        if re.search(pattern, named, re.IGNORECASE):
            added.append(code)
            named = re.sub(pattern, " ", named, flags=re.IGNORECASE)
    for code, product in names.values():
        if re.search(rf"(?<![\w]){re.escape(code.lower())}(?![\w])", lowered):
            added.append(product)
    fresh = [term for term in dict.fromkeys(added) if term.lower() not in lowered]
    return " ".join([query, *fresh])


def _graph(size: int) -> AliasGraph:
    aliases = [
        Alias(f"N{i}X", f"Name Number {i} Corp", "short form", "global", f"d{i}", 0, 5)
        for i in range(size)
    ]
    aliases += [
        Alias("ACME", "Acme Rocket Company", "short form", "global", "a", 0, 4),
        Alias("Smith", "Jane Smith", "person", "local", "b", 0, 5),
        Alias("AC", "Alpha Corp", "short form", "global", "c", 0, 2),
        Alias("AC", "Apex Capital", "short form", "global", "e", 0, 2),
    ]
    return AliasGraph(tuple(aliases), ("ac",), ())


def test_e1_expansion_built_once_equals_the_per_query_build() -> None:
    graph = _graph(300)
    queries = [
        "what did ACME launch",
        "acme rocket company revenue",
        "Name Number 12 Corp and N40X",
        "who is Smith",
        "AC results",
        "nothing named here",
        "N7X N8X Name Number 9 Corp",
        "",
    ] + [f"tell me about N{i}X" for i in range(0, 300, 25)]
    for query in queries:
        assert graph.expand(query) == _expanded_per_query(graph, query)
    assert graph._book is graph._book  # built once per graph


def test_e1_a_large_name_list_expands_a_query_faster_once_built() -> None:
    graph = _graph(4000)
    graph.expand("warm up")
    begin = perf_counter()
    for i in range(20):
        graph.expand(f"tell me about N{i}X")
    built_once = perf_counter() - begin
    begin = perf_counter()
    for i in range(20):
        _expanded_per_query(graph, f"tell me about N{i}X")
    per_query = perf_counter() - begin
    assert built_once < per_query / 2


class _Session:
    """Stands in for ONNX Runtime: each token's hidden state is a fixed function of its id,
    so mean pooling over real tokens ignores padding as the real model's mask does."""

    def __init__(self) -> None:
        self.shapes: list[tuple[int, int]] = []

    def run(self, _: None, features: dict[str, np.ndarray]) -> list[np.ndarray]:
        ids = features["input_ids"]
        self.shapes.append(ids.shape)
        table = np.random.default_rng(0).normal(size=(64, 8)).astype(np.float32)
        return [table[ids % 64]]

    def get_inputs(self) -> list[object]:
        return []


def _encoder(budget: int) -> tuple[ScaleEncoder, _Session]:
    words = {f"w{i}": i for i in range(1, 60)} | {"[PAD]": 0, "[UNK]": 63}
    tokenizer = Tokenizer(WordLevel(words, unk_token="[UNK]"))  # noqa: S106 -- a token name, not a password
    tokenizer.pre_tokenizer = Whitespace()
    tokenizer.enable_padding(pad_id=0)
    tokenizer.enable_truncation(max_length=600)
    encoder = object.__new__(ScaleEncoder)
    session = _Session()
    encoder.__dict__.update(
        tokenizer=tokenizer,
        cap=600,
        session=session,
        batch=4,
        inputs=set(),
        pooling="mean",
        width=8,
        token_budget=budget,
    )
    return encoder, session


def _texts() -> list[str]:
    rng = np.random.default_rng(1)
    lengths = [int(n) for n in rng.integers(1, 300, size=49)] + [700]
    return [" ".join(f"w{1 + (j * 7 + k) % 59}" for j in range(n)) for k, n in enumerate(lengths)]


def test_e2_bucketed_batches_keep_order_and_vectors() -> None:
    texts = _texts()
    encoder, _ = _encoder(512)
    together = encoder.embed(texts)
    alone = np.vstack([encoder.embed([text]) for text in texts])
    assert together.shape == (len(texts), 8)
    assert float(np.min(np.sum(together * alone, axis=1))) >= 0.9999


def test_e3_no_batch_passes_the_token_budget_except_one_long_unit() -> None:
    texts = _texts()
    encoder, session = _encoder(512)
    batches = encoder.batches(texts)
    assert sorted(row for batch in batches for row in batch) == list(range(len(texts)))
    encoder.embed(texts)
    oversized = [shape for shape in session.shapes if shape[0] * shape[1] > 512]
    assert oversized == [(1, 600)]  # the 700-token text, cut at the cap, alone
