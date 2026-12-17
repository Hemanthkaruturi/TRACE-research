import re
from collections.abc import Sequence
from pathlib import Path

import tantivy

from core.retrieval.corpus import Unit
from core.retrieval.scoring import Hit


class Lexical:
    def __init__(self, units: Sequence[Unit], directory: Path) -> None:
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        builder = tantivy.SchemaBuilder()
        builder.add_text_field("evidence")
        builder.add_unsigned_field("ordinal", stored=True)
        self.schema = builder.build()
        self.index = tantivy.Index(self.schema, path=str(directory), reuse=False)
        writer = self.index.writer(heap_size=32_000_000, num_threads=1)
        for unit in units:
            record = tantivy.Document()
            record.add_unsigned("ordinal", unit.index)
            record.add_text("evidence", unit.index_text)
            writer.add_document(record)
        writer.commit()
        writer.wait_merging_threads()
        self.index.reload()
        self.searcher = self.index.searcher()

    @property
    def bytes(self) -> int:
        return sum(path.stat().st_size for path in self.directory.iterdir() if path.is_file())

    def rank(self, query: str, limit: int = 256) -> list[Hit]:
        terms = list(dict.fromkeys(re.findall(r"[^\W_]+", query.lower())))
        if not terms:
            return []
        tree = tantivy.Query.boolean_query(
            [
                (tantivy.Occur.Should, tantivy.Query.term_query(self.schema, "evidence", term))
                for term in terms
            ]
        )
        result = self.searcher.search(tree, limit=limit, count=False)
        return [
            Hit(int(self.searcher.doc(address)["ordinal"][0]), float(score))
            for score, address in result.hits
        ]
