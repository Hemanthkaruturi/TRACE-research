import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import httpx

from config.paraphrase import (
    CHECK_REASONING,
    CHECK_TOKENS,
    CHECKER,
    PARAPHRASE_BUDGET_USD,
    REVIEW_SAMPLE,
    REWRITE_ATTEMPTS,
    REWRITE_TOKENS,
    REWRITER,
)
from connectors.llm.openrouter import OpenRouterChat, SpendCap, SpendCapError
from core.retrieval.corpus import stable_order
from core.retrieval.overlap import (
    REUSE_LIMIT,
    content_words,
    protected_terms,
    reuse,
    shared_fraction,
)

_REWRITE = (
    "Rewrite the user's question so it asks for exactly the same information. Keep every "
    "term listed under 'Keep verbatim' exactly as written, and keep every constraint such as "
    "a date, a scope or the word 'default'. Avoid each word listed under 'Avoid' and its "
    "obvious variants by describing the same idea in other words, never by swapping in a "
    "different concept. Do not reuse the rest of the original phrasing. Do not answer the "
    "question. Return only the rewritten question."
)
_CHECK = (
    "You check a rewrite of a search question. Reply DIFFERENT if any of these is true: a "
    "domain term was replaced by a different concept (an office bridge is not a gateway, a "
    "contractor is not a vendor, timeouts are not delays, non-streaming requests are not batch "
    "operations); a product, feature, API or project name was changed, shortened or dropped; "
    "a constraint was added, dropped or changed, such as a date ('last March' is not 'late "
    "March'), a scope, or the word 'default'; the subject became vaguer or could now mean "
    "something else; or the given answer would no longer answer the rewrite fully. Otherwise "
    "reply SAME. Start with SAME or DIFFERENT, then a colon and one short reason."
)


_VERDICT = re.compile(r"\W*(SAME|DIFFERENT)\b", re.IGNORECASE)


@dataclass(frozen=True)
class ParaphraseItem:
    id: str
    text: str
    shared: frozenset[str]
    answer: str


def verdict(reply: str) -> tuple[str, str]:
    match = _VERDICT.match(reply)
    if match is None:
        return "unparsed", reply.strip()
    return match.group(1).lower(), reply[match.end() :].strip(" :.-\n")


def _attempt(
    item: ParaphraseItem,
    rewriter: OpenRouterChat,
    checker: OpenRouterChat,
    previous: object,
    rejection: object,
) -> tuple[str, str, str]:
    """One rewrite and its check. A rejected earlier rewrite is shown with its reason."""
    keep = protected_terms(item.text)
    avoid = sorted(content_words(item.text) - {term.lower() for term in keep})
    request = (
        f"Question: {item.text}\nKeep verbatim: {', '.join(sorted(keep))}\n"
        f"Avoid: {', '.join(avoid)}"
    )
    if previous:
        request += (
            f"\nA previous rewrite was rejected.\nRejected rewrite: {previous}\nReason: {rejection}"
        )
    rewrite = rewriter.complete(_REWRITE, request, REWRITE_TOKENS)
    repeated = reuse(item.text, rewrite)
    if repeated >= REUSE_LIMIT:
        return rewrite, "too_close", f"reuses {repeated:.2f} of the original wording"
    reply = checker.complete(
        _CHECK, f"Original: {item.text}\nRewrite: {rewrite}\nAnswer: {item.answer}", CHECK_TOKENS
    )
    outcome, reason = verdict(reply)
    return rewrite, outcome, reason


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
    checker = OpenRouterChat(CHECKER, key, cap, transport, reasoning=CHECK_REASONING)
    counts = {"same": 0, "different": 0, "too_close": 0, "unparsed": 0, "failed": 0}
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
                for attempt in range(1, REWRITE_ATTEMPTS + 1):
                    rewrite, outcome, reason = _attempt(
                        item, rewriter, checker, row.get("rewrite"), row.get("reason")
                    )
                    row.update(
                        rewrite=rewrite,
                        reuse=reuse(item.text, rewrite),
                        attempts=attempt,
                        reason=reason,
                    )
                    if outcome == "same":
                        break
            except SpendCapError as error:
                stopped = str(error)
                unresolved = [entry.id for entry in items[position:]]
                break
            except (ValueError, KeyError, httpx.HTTPError) as error:
                row.update(verdict="failed", reason=f"{type(error).__name__}: {error}")
            else:
                row.update(
                    verdict=outcome,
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
