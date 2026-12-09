"""DTOs for the schema explorer and admin index endpoints (docs/05-api-spec.md)."""

from uuid import UUID

from pydantic import BaseModel, Field


class TableSummaryOut(BaseModel):
    name: str
    label: str | None
    description: str
    column_count: int
    row_count_estimate: int


class TablePageOut(BaseModel):
    items: list[TableSummaryOut]
    next_cursor: str | None


class ColumnOut(BaseModel):
    name: str
    type: str
    description: str | None
    references: str | None = None
    values: list[str] = []


class RelatedOut(BaseModel):
    table: str
    via: str  # "partner_id ->" (this table refers to it) or "<- order_id" (it refers to this one)


class TableDetailOut(BaseModel):
    name: str
    label: str | None
    description: str
    row_count_estimate: int
    columns: list[ColumnOut]
    related: list[RelatedOut]


class IndexStatusOut(BaseModel):
    indexed: bool
    schema_hash: str
    card_count: int
    built_at: str | None


class RebuildIn(BaseModel):
    describe_missing: bool = Field(
        True, description="Ask the LLM for missing descriptions (costs ₹)"
    )


class JobCreatedOut(BaseModel):
    job_id: UUID


class JobOut(BaseModel):
    status: str
    progress: float
    cost_inr: float
    tables: int
    described: int
    embedded: int
    unchanged: int
    error: str | None = None
