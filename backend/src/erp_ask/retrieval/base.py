"""Retrieval strategies pick the tables the SQL writer gets to see (strategy pattern)."""

from typing import Protocol
from uuid import UUID

from erp_ask.domain.schema import ScoredTable


class SchemaRetriever(Protocol):
    name: str

    async def retrieve(
        self, question: str, question_id: UUID | None = None
    ) -> list[ScoredTable]: ...
