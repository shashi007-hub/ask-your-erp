"""Reciprocal rank fusion: combine rankings by position, not by incomparable raw scores."""

from collections.abc import Sequence

from erp_ask.domain.cards import ScoredCard

RRF_K = 60  # standard constant (Cormack et al., 2009)


def reciprocal_rank_fusion(rankings: Sequence[Sequence[ScoredCard]], k: int) -> list[ScoredCard]:
    scores: dict[str, float] = {}
    cards = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item.card.key] = scores.get(item.card.key, 0.0) + 1.0 / (RRF_K + rank)
            cards[item.card.key] = item.card
    ordered = sorted(scores, key=lambda key: -scores[key])
    return [ScoredCard(cards[key], scores[key]) for key in ordered[:k]]
