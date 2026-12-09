"""Baseline: every table. Only usable while the whole schema fits in the prompt budget."""

from uuid import UUID

from erp_ask.domain.schema import SchemaCatalog, ScoredTable


class FullSchemaRetriever:
    name = "full_schema"

    def __init__(self, catalog: SchemaCatalog) -> None:
        self._catalog = catalog

    async def retrieve(self, question: str, question_id: UUID | None = None) -> list[ScoredTable]:
        return [ScoredTable(t, 1.0) for t in self._catalog.tables]
