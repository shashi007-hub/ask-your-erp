"""Schema explorer: GET /api/schema/tables, /schema/tables/{name}, /schema/status."""

from typing import Annotated

from fastapi import APIRouter, Query

from erp_ask.api.deps import ContainerDep, PrincipalDep
from erp_ask.api.schemas.schema import (
    ColumnOut,
    IndexStatusOut,
    RelatedOut,
    TableDetailOut,
    TablePageOut,
    TableSummaryOut,
)
from erp_ask.domain.errors import IndexNotReadyError, NotFoundError
from erp_ask.domain.schema import SchemaCatalog, SchemaTable

router = APIRouter(prefix="/schema", tags=["schema"])
MAX_RELATED = 25


@router.get("/tables")
async def list_tables(
    _: PrincipalDep,
    container: ContainerDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: str | None = None,
) -> TablePageOut:
    rows = await container.index.store.summaries(q, limit + 1, cursor)
    items = [
        TableSummaryOut(
            name=r.key, label=r.label, description=r.description,
            column_count=r.column_count, row_count_estimate=r.row_estimate,
        )
        for r in rows[:limit]
    ]  # fmt: skip
    return TablePageOut(items=items, next_cursor=items[-1].name if len(rows) > limit else None)


@router.get("/tables/{name}")
async def table_detail(name: str, _: PrincipalDep, container: ContainerDep) -> TableDetailOut:
    schema = container.index.schema
    if schema.catalog is None:
        raise IndexNotReadyError("The schema is still loading. Try again shortly.")
    table = schema.catalog.get(name)
    if table is None:
        raise NotFoundError(f"No table named {name}")
    card = schema.cards.get(name)
    return TableDetailOut(
        name=table.name,
        label=table.label,
        description=card.description if card else (table.label or ""),
        row_count_estimate=table.row_estimate,
        columns=[
            ColumnOut(
                name=c.name,
                type=c.type,
                description=c.label,
                references=c.references,
                values=list(c.samples),
            )
            for c in table.columns
        ],
        related=_related(table, schema.catalog),
    )


@router.get("/status")
async def status(_: PrincipalDep, container: ContainerDep) -> IndexStatusOut:
    s = await container.index.store.status()
    return IndexStatusOut(
        indexed=s.indexed, schema_hash=s.schema_hash, card_count=s.card_count, built_at=s.built_at
    )


def _related(table: SchemaTable, catalog: SchemaCatalog) -> list[RelatedOut]:
    out = [
        RelatedOut(table=c.references, via=f"{c.name} ->") for c in table.columns if c.references
    ]
    for other in catalog.tables:
        out += [
            RelatedOut(table=other.name, via=f"<- {c.name}")
            for c in other.columns
            if c.references == table.name and other.name != table.name
        ]
    return out[:MAX_RELATED]
