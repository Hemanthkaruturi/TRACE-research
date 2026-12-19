"""G1 (spec 005 T013): a 50-alias precision sheet per domain, re-rating after the G1 fix round, seed 20261220.

Run from the repo root: uv run python runs/g1-alias-sheets-3/rerate_sheets.py
"""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from config.confirmation import ALIAS_FIX_SEED  # noqa: E402 -- the repo root is on the path only now
from confirmation_track import _domain  # noqa: E402
from connectors.corpus.sheets import alias_sheet  # noqa: E402
from core.retrieval.aliases import alias_graph  # noqa: E402

OUT = Path("runs/g1-alias-sheets-3")
DOMAINS = (
    "SEC EDGAR 10-K filings",
)
_UNUSED = (
    "Aster 7 v2.1",
    "BeIR/scifact",
    "BeIR/arguana",
    "LegalBench-RAG",
    "BeIR/nq",
    "EnterpriseRAG-Bench 20M",
    "English Wikinews",
)
for name in DOMAINS:
    domain, _ = _domain(name, "original")
    graph = alias_graph(domain.documents)
    slug = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-")
    alias_sheet(
        OUT / f"{slug}.csv",
        graph,
        {doc.id: doc for doc in domain.documents},
        ALIAS_FIX_SEED,
    )
    kinds = dict(Counter(item.kind for item in graph.aliases))
    print(name, "aliases", len(graph.aliases), kinds, "ambiguous", len(graph.ambiguous))
