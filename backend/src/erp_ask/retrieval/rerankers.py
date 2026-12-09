"""Reranker port: reorder candidate cards for a question and keep the best top_k."""

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from erp_ask.domain.cards import ScoredCard


class Reranker(Protocol):
    async def rerank(
        self, question: str, candidates: Sequence[ScoredCard], top_k: int, question_id: UUID | None
    ) -> list[ScoredCard]: ...
