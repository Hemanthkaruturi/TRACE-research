import json
from collections.abc import Callable

import httpx
import pytest

from connectors.llm.paraphrase_run import ParaphraseItem, paraphrase
from core.retrieval.corpus import Question
from core.retrieval.overlap import (
    paired_difference,
    shared_fraction,
    shared_words,
    tercile_cuts,
    third,
)
from core.retrieval.scale import ScaleMeasurements, summarize


def test_shared_words_and_fixed_thirds() -> None:
    # E1: stop words drop out and later paraphrases are binned with the original cuts.
    question = "What GIF did Alan make for the QBR?"
    shared = shared_words(question, ["Alan posted the GIF in the QBR pack"])
    assert shared == {"gif", "alan", "qbr"}
    assert shared_fraction(question, shared) == pytest.approx(3 / 4)
    cuts = tercile_cuts([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9])
    bins = [third(value, cuts) for value in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)]
    assert [bins.count(name) for name in ("low", "mid", "high")] == [3, 3, 3]
    assert third(shared_fraction("Which animated demo was promised?", shared), cuts) == "low"
    with pytest.raises(ValueError, match="three questions"):
        tercile_cuts([0.5, 0.6])


def test_overlap_thirds_become_report_slices() -> None:
    questions = [Question(f"q{n}", "text", "basic", frozenset({"d"})) for n in range(3)]
    measured = ScaleMeasurements(
        {f"q{n}": {"recall8k": float(n % 2), "wall_ms": 1.0} for n in range(3)}
    )
    summary = summarize(measured, questions, 7, thirds={"q0": "low", "q1": "low", "q2": "high"})
    assert summary["overlap/low"]["recall8k"]["n"] == 2  # type: ignore[index]
    assert summary["overlap/high"]["recall8k"]["value"] == 0.0  # type: ignore[index]
    assert "overlap/mid" not in summary


def test_paired_difference_uses_shared_ids() -> None:
    # E7: a question missing from the paraphrased set is left out of the pairing.
    original = {f"q{n}": 1.0 for n in range(5)}
    paraphrased = {f"q{n}": 0.5 for n in range(4)}
    difference = paired_difference(paraphrased, original, 13)
    assert difference["n"] == 4
    assert difference["value"] == pytest.approx(-0.5)
    same = paired_difference(original, original, 13)
    assert same["low"] == same["high"] == 0.0


def _chat(
    reply: Callable[[str, str], str], cost: float, seen: list[dict[str, object]]
) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            endpoint = {
                "tag": "deepinfra/fp8",
                "quantization": "fp8",
                "pricing": {"prompt": "0.000001", "completion": "0.00001"},
            }
            return httpx.Response(200, json={"data": {"endpoints": [endpoint]}})
        body = json.loads(request.content)
        seen.append(body)
        text = reply(body["model"], body["messages"][1]["content"])
        return httpx.Response(
            200,
            json={
                "provider": "DeepInfra",
                "model": body["model"],
                "usage": {"cost": cost},
                "choices": [{"message": {"content": text}}],
            },
        )

    return httpx.MockTransport(handle)


_ITEMS = [
    ParaphraseItem(
        f"q{n}", "What GIF did Alan make for the QBR?", frozenset({"gif", "alan", "qbr"}), "A demo"
    )
    for n in range(3)
]


def _replies(check: str) -> Callable[[str, str], str]:
    def reply(model: str, _text: str) -> str:
        return (
            "Which animated demo was promised for the renewal review?" if "qwen" in model else check
        )

    return reply


def test_paraphrase_records_rewrite_verdict_and_cost() -> None:
    # E2: the rewriter sees the words to avoid and no document text.
    seen: list[dict[str, object]] = []
    rows: list[dict[str, object]] = []
    summary = paraphrase(
        _ITEMS, "secret-key", rows.append, 7, _chat(_replies("SAME: same need"), 0.01, seen)
    )
    rewrite_prompt = seen[0]["messages"][1]["content"]  # type: ignore[index]
    assert "Words to avoid: alan, gif, qbr" in rewrite_prompt
    assert rewrite_prompt.count("\n") == 1
    assert [row["verdict"] for row in rows] == ["same"] * 3
    assert rows[0]["overlap_before"] == pytest.approx(0.75)
    assert rows[0]["overlap_after"] == 0.0
    assert rows[0]["cost_usd"] == pytest.approx(0.02)
    assert summary["spent_usd"] == pytest.approx(0.06)
    assert summary["served"] == [
        ("DeepInfra", "deepseek/deepseek-v4-flash"),
        ("DeepInfra", "qwen/qwen3.5-35b-a3b"),
    ]
    assert sorted(summary["review_ids"]) == ["q0", "q1", "q2"]  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("check", "expected"), [("DIFFERENT: drops the date", "different"), ("maybe", "unparsed")]
)
def test_rejected_or_unclear_checks_are_not_passed(check: str, expected: str) -> None:
    # E3
    rows: list[dict[str, object]] = []
    summary = paraphrase(_ITEMS[:1], "k", rows.append, 7, _chat(_replies(check), 0.01, []))
    assert rows[0]["verdict"] == expected
    assert summary["review_ids"] == []
    assert summary["verdicts"][expected] == 1  # type: ignore[index]


def test_paraphrase_stops_before_the_cap_and_keeps_the_key_out() -> None:
    # E4: the second question's rewrite would pass US$2, so it and the rest are unresolved.
    rows: list[dict[str, object]] = []
    summary = paraphrase(
        _ITEMS, "secret-key", rows.append, 7, _chat(_replies("SAME: ok"), 0.9995, [])
    )
    assert len(rows) == 1
    assert summary["unresolved"] == ["q1", "q2"]
    assert summary["stopped"]
    assert "secret-key" not in json.dumps([rows, summary])
