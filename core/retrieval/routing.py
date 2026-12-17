from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from core.retrieval.annotations import alias_key
from core.retrieval.corpus import Unit
from core.retrieval.scoring import Hit, reciprocal_rank


@dataclass(frozen=True)
class RoutingCard:
    source_id: str
    version: str
    title: str
    fields: tuple[str, ...]
    gist: str
    entities: tuple[str, ...]

    def text(
        self, aliases: dict[str, str], include_gist: bool = True, resolve_entities: bool = True
    ) -> str:
        entity_values = (
            tuple(aliases.get(alias_key(entity), entity) for entity in self.entities)
            if resolve_entities
            else self.entities
        )
        parts = (self.title, *self.fields, *entity_values, self.gist if include_gist else "")
        return "\n".join(part for part in parts if part)


def card_aliases(cards: Sequence[RoutingCard]) -> dict[str, str]:
    expansions: dict[str, set[str]] = defaultdict(set)
    canonical = {}
    for card in cards:
        for entity in card.entities:
            key = alias_key(entity)
            if not key:
                continue
            canonical[key] = key
            words = key.split()
            if len(words) > 1:
                acronym = "".join(word[0] for word in words)
                if len(acronym) >= 2:
                    expansions[acronym].add(key)
    for compact, long_forms in expansions.items():
        if len(long_forms) == 1 and compact in canonical:
            canonical[compact] = next(iter(long_forms))
    return canonical


def evidence_by_source(units: Sequence[Unit]) -> dict[str, list[int]]:
    grouped: dict[str, list[int]] = defaultdict(list)
    for position, unit in enumerate(units):
        if unit.index != position:
            raise ValueError("Evidence IDs must map to the original unit index")
        grouped[unit.source_id].append(position)
    return dict(grouped)


def promote_cards(
    direct: Sequence[Hit],
    routed: Sequence[Hit],
    cards: Sequence[RoutingCard],
    units: Sequence[Unit],
    grouped: dict[str, list[int]],
    score: Callable[[list[int]], list[Hit]],
    allowed: frozenset[str] | None = None,
) -> list[Hit]:
    original = [hit for hit in direct if allowed is None or units[hit.index].source_id in allowed]
    promoted_ids: list[int] = []
    for route in routed[:32]:
        card = cards[route.index]
        if allowed is not None and card.source_id not in allowed:
            continue
        promoted_ids.extend(
            index
            for index in grouped.get(card.source_id, ())
            if units[index].version == card.version
        )
    ranked = score(list(dict.fromkeys(promoted_ids)))
    return reciprocal_rank(original, ranked)
