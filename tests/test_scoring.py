from pathlib import Path

import pytest

from connectors.corpus.releases import questions
from core.retrieval.corpus import (
    Document,
    Question,
    make_tiers,
    select_pool,
    split_questions,
    unitize,
)
from core.retrieval.scoring import Hit, allowed, ndcg, pack, rank_documents, recall


def offsets(text: str) -> list[tuple[int, int]]:
    return [(index, index + 1) for index, char in enumerate(text) if char != " "]


def test_split_is_stratified_and_order_independent() -> None:
    items = [Question(str(i), str(i), str(i % 3), frozenset({"g"})) for i in range(15)]
    dev, test = split_questions(items, 31, 15)
    assert (dev, test) == split_questions(items[::-1], 31, 15)
    assert len(dev) == 3 and len(test) == 12
    assert set(dev).isdisjoint(test)


def test_gold_is_preserved_in_nested_tiers() -> None:
    docs = [Document(str(i), "", "slack", "testing") for i in range(5)]
    gold = frozenset({"2", "3", "missing"})
    pool, missing = select_pool(docs, gold, 3, 3)
    tiers = make_tiers(pool, gold, [2, 22], len)
    assert missing == {"missing"}
    assert {doc.id for doc in tiers[2][0]} == {"2", "3"}
    assert tiers[22][0][:2] == tiers[2][0]


def test_ranking_relevance_counts_each_document_once() -> None:
    docs = [Document("x", "", "slack", "abc def"), Document("y", "", "gmail", "gh")]
    units = unitize(docs, offsets, size=3)
    ranking = rank_documents([Hit(0, 3), Hit(1, 2)], units)
    assert ranking == ["x"]
    assert recall(ranking, frozenset({"x", "y"}), 20) == 0.5
    assert recall([], frozenset({"x"}), 20) == 0
    assert ndcg(["x"], frozenset({"x"}), 10) == 1
    assert ndcg(["x"], frozenset(), 10) == 0


def test_citation_version_and_access() -> None:
    slack = Document("s", "Slack", "slack", "café")
    gmail = Document("g", "Gmail", "gmail", "private report")
    units = unitize([slack, gmail], offsets)
    assert units[0].resolves(slack)
    assert not units[0].resolves(Document("s", "Slack", "slack", "cafe"))
    restricted = allowed([Hit(1, 2), Hit(0, 1)], units, frozenset({"s"}))
    assert pack(restricted, units, 4) == [Hit(0, 1)]
    assert pack(restricted, units, 3) == []


def test_empty_primary_questions_reports_failure(tmp_path: Path) -> None:
    path = tmp_path / "questions.jsonl"
    path.write_text("")
    with pytest.raises(ValueError, match="No benchmark relevance labels"):
        questions(path)
