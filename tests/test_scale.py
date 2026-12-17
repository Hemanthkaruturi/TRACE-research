import pytest

from core.retrieval.corpus import Document, Question, make_tiers, unitize
from core.retrieval.scale import cohort_summary, evaluate, interval, partition, teacher_panel
from core.retrieval.scoring import Hit
from tests.test_scoring import offsets


def test_partition_and_evidence_denominators() -> None:
    questions = [
        Question("old", "a", "basic", frozenset({"doc"})),
        Question("fresh", "b", "conflicting", frozenset({"doc", "lost"})),
        Question("no-label", "c", "high_level", frozenset()),
    ]
    cohort = partition(questions, ["old"])
    stats = cohort_summary(cohort.holdout, frozenset({"doc"}))
    assert stats["labeled"] == stats["unlabeled"] == 1
    assert stats["unresolved_document_ids"] == ["lost"]
    assert teacher_panel(cohort.holdout, 17, 2) == teacher_panel(cohort.holdout[::-1], 17, 2)
    with pytest.raises(ValueError, match="Duplicate"):
        partition(questions, ["old", "old"])
    with pytest.raises(ValueError, match="nonempty subset"):
        partition(questions, ["unknown"])


def test_bootstrap_paired_percentiles_are_deterministic() -> None:
    scores = {"q1": 0.0, "q2": 0.5, "q3": 1.0}
    assert interval(scores, 5, repeat=100) == interval(
        dict(reversed(list(scores.items()))), 5, repeat=100
    )
    for statistic in ("mean", "p95"):
        assert interval(scores, 5, repeat=100, statistic=statistic, paired=scores) == {
            "n": 3,
            "value": 0.0,
            "low": 0.0,
            "high": 0.0,
        }
    with pytest.raises(ValueError, match="identical question IDs"):
        interval(scores, 5, paired={"q1": 1})


def test_nested_tiers_and_deduplicated_retrieval() -> None:
    public = Document("a", "Policy", "wiki", "allow café exports")
    restricted = Document("b", "", "mail", "private evidence")
    tiers = make_tiers([public, restricted], frozenset({"a"}), [1, 30], len)
    assert tiers[1][0] == [public]
    assert tiers[30][0] == [public, restricted]
    units = unitize([public, restricted], offsets, size=10)
    result = evaluate(
        [Question("q", "exports", "basic", frozenset({"a"}))],
        units,
        {"a": public, "b": restricted},
        lambda _: [Hit(0, 2), Hit(1, 1), Hit(2, 0)],
    )
    assert result.metrics["q"]["precision10"] == pytest.approx(0.1)
    assert result.metrics["q"]["recall8k"] == 1
    assert result.audit["invalid_citations"] == result.audit["unauthorized_units"] == 0
