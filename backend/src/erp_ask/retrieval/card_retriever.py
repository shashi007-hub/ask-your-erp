"""Card-based retrieval (strategy): dense | lexical | hybrid candidates, optional reranker, cap.

The SQL writer then sees each kept table as DDL plus its description and code values.
"""

from collections.abc import Awaitable, Callable, Mapping
from uuid import UUID

from erp_ask.domain.cards import Card, ScoredCard
from erp_ask.domain.schema import SchemaCatalog, ScoredTable
from erp_ask.indexing.card_builder import prompt_text
from erp_ask.retrieval.fusion import reciprocal_rank_fusion
from erp_ask.retrieval.rerankers import Reranker

Search = Callable[[str, int], Awaitable[list[ScoredCard]]]


class CardRetriever:
    def __init__(
        self,
        name: str,
        searches: list[Search],
        catalog: SchemaCatalog,
        cards: Mapping[str, Card],
        top_k: int,
        candidates: int = 40,
        reranker: Reranker | None = None,
    ) -> None:
        self.name = name
        self._searches = searches
        self._catalog = catalog
        self._cards = cards
        self._top_k = top_k
        self._candidates = candidates
        self._reranker = reranker

    async def retrieve(self, question: str, question_id: UUID | None = None) -> list[ScoredTable]:
        rankings = [await search(question, self._candidates) for search in self._searches]
        pool = (
            rankings[0]
            if len(rankings) == 1
            else reciprocal_rank_fusion(rankings, self._candidates)
        )
        if self._reranker is not None:
            kept = await self._reranker.rerank(question, pool, self._top_k, question_id)
        else:
            kept = pool[: self._top_k]
        return [st for s in kept if (st := self._scored_table(s)) is not None]

    def _scored_table(self, scored: ScoredCard) -> ScoredTable | None:
        table = self._catalog.get(scored.card.key)
        if table is None:  # card from an older index for a table that no longer exists
            return None
        prompt = prompt_text(table, self._cards[table.name].description)
        return ScoredTable(table, round(scored.score, 4), "retrieved", prompt)
