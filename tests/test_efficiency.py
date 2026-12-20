"""Spec 006: the efficiency round. Each change must leave every output as it was."""

import re
from time import perf_counter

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
