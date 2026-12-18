from collections.abc import Callable, Sequence
from dataclasses import dataclass

import httpx

from config.paraphrase import (
    CHECK_TOKENS,
    CHECKER,
    PARAPHRASE_BUDGET_USD,
    REVIEW_SAMPLE,
    REWRITE_TOKENS,
    REWRITER,
)
from connectors.llm.openrouter import OpenRouterChat, SpendCap, SpendCapError
from core.retrieval.corpus import stable_order
from core.retrieval.overlap import content_words, shared_fraction

_REWRITE = (
    "Rewrite the user's question so it asks for exactly the same information with every "
    "constraint kept. Avoid each listed word and its obvious variants; describe the idea in "
    "other words instead. A listed person's name or a number may stay only when the request "
    "cannot be identified without it. Do not answer the question. Return only the rewritten "
    "question."
)
_CHECK = (
    "Compare an original question with a rewrite. Reply SAME if the rewrite asks for the "
    "same information and the given answer still answers it fully, otherwise DIFFERENT. "
    "Start with SAME or DIFFERENT, then a colon and one short reason."
)


@dataclass(frozen=True)
class ParaphraseItem:
    id: str
    text: str
    shared: frozenset[str]
    answer: str


def verdict(reply: str) -> tuple[str, str]:
    head, _, reason = reply.partition(":")
    word = head.strip().upper()
    if word in {"SAME", "DIFFERENT"}:
        return word.lower(), reason.strip()
    return "unparsed", reply.strip()


def paraphrase(
    items: Sequence[ParaphraseItem],
    key: str,
    write: Callable[[dict[str, object]], None],
    seed: int,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, object]:
    """Rewrite and check each question in order, writing one row per question as it finishes.

    The rewriter is shown the question and the words to avoid, never a document.
    """
    cap = SpendCap(PARAPHRASE_BUDGET_USD)
    rewriter = OpenRouterChat(REWRITER, key, cap, transport)
    checker = OpenRouterChat(CHECKER, key, cap, transport)
    counts = {"same": 0, "different": 0, "unparsed": 0, "failed": 0}
    passed: list[str] = []
    unresolved: list[str] = []
    stopped = None
    try:
        for position, item in enumerate(items):
            before = cap.spent_usd
            row: dict[str, object] = {
                "id": item.id,
                "original": item.text,
                "shared_words": sorted(item.shared),
                "overlap_before": shared_fraction(item.text, item.shared),
            }
            try:
                rewrite = rewriter.complete(
                    _REWRITE,
                    f"Question: {item.text}\nWords to avoid: {', '.join(sorted(item.shared))}",
                    REWRITE_TOKENS,
                )
                reply = checker.complete(
                    _CHECK,
                    f"Original: {item.text}\nRewrite: {rewrite}\nAnswer: {item.answer}",
                    CHECK_TOKENS,
                )
            except SpendCapError as error:
                stopped = str(error)
                unresolved = [entry.id for entry in items[position:]]
                break
            except (ValueError, KeyError, httpx.HTTPError) as error:
                row.update(verdict="failed", reason=f"{type(error).__name__}: {error}")
            else:
                outcome, reason = verdict(reply)
                row.update(
                    rewrite=rewrite,
                    verdict=outcome,
                    reason=reason,
                    overlap_after=shared_fraction(rewrite, item.shared),
                    keeps_every_shared_word=bool(item.shared)
                    and item.shared <= content_words(rewrite),
                )
                if outcome == "same":
                    passed.append(item.id)
            counts[str(row["verdict"])] += 1
            row["cost_usd"] = cap.spent_usd - before
            write(row)
    finally:
        rewriter.close()
        checker.close()
    return {
        "rewriter": REWRITER.release.name,
        "checker": CHECKER.release.name,
        "served": sorted({*rewriter.served, *checker.served}),
        "quantization": {"rewriter": rewriter.quantization, "checker": checker.quantization},
        "spent_usd": cap.spent_usd,
        "cap_usd": PARAPHRASE_BUDGET_USD,
        "verdicts": counts,
        "stopped": stopped,
        "unresolved": unresolved,
        "review_ids": sorted(passed, key=lambda key: stable_order(seed, key))[:REVIEW_SAMPLE],
    }
