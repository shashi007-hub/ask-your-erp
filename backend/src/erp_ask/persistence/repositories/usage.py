"""SQL aggregates over llm_calls for the expense tracker."""

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, Date, Row, Select, cast, func, select
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.usage import (
    CallFilter,
    CallRow,
    DaySpend,
    ModelSpend,
    StepSpend,
    TimeRange,
    UsageTotals,
)
from erp_ask.persistence.tables import llm_calls

c = llm_calls.c
COST = func.coalesce(func.sum(c.cost_inr), 0)
APP = c.source == "app"
HIDDEN = {"index_job_id", "cached", "source"}  # llm_calls columns the calls list does not show


def _in(window: TimeRange) -> tuple[ColumnElement[bool], ColumnElement[bool]]:
    return (c.at >= window.start, c.at < window.end)


class SqlUsageQueries:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def _all(self, query: Select[Any]) -> Sequence[Row[Any]]:
        async with self._engine.connect() as conn:
            rows: Sequence[Row[Any]] = (await conn.execute(query)).all()
        return rows

    async def totals(self, window: TimeRange) -> UsageTotals:
        query = select(
            COST.label("total"),
            func.count().label("calls"),
            func.coalesce(func.sum(c.prompt_tokens), 0).label("prompt"),
            func.coalesce(func.sum(c.completion_tokens), 0).label("completion"),
            func.count().filter(c.tokens_estimated).label("estimated"),
            func.count(func.distinct(c.question_id)).filter(APP).label("questions"),
            func.coalesce(func.sum(c.cost_inr).filter(c.question_id.is_not(None), APP), 0).label(
                "qcost"
            ),
            func.coalesce(func.sum(c.cost_inr).filter(c.source == "eval"), 0).label("ecost"),
            func.coalesce(func.sum(c.cost_inr).filter(c.index_job_id.is_not(None)), 0).label(
                "icost"
            ),
        ).where(*_in(window))
        async with self._engine.connect() as conn:
            r = (await conn.execute(query)).one()
        return UsageTotals(
            total_inr=Decimal(r.total),
            calls=r.calls,
            prompt_tokens=int(r.prompt),
            completion_tokens=int(r.completion),
            estimated_calls=r.estimated,
            questions=r.questions,
            question_cost_inr=Decimal(r.qcost),
            index_cost_inr=Decimal(r.icost),
            eval_cost_inr=Decimal(r.ecost),
        )

    async def daily(self, window: TimeRange) -> list[DaySpend]:
        day = cast(func.timezone("UTC", c.at), Date).label("day")
        query = select(day, COST.label("total"), func.count().label("calls"))
        rows = await self._all(query.where(*_in(window)).group_by(day).order_by(day))
        return [DaySpend(day=r.day, total_inr=Decimal(r.total), calls=r.calls) for r in rows]

    async def by_model(self, window: TimeRange) -> list[ModelSpend]:
        query = select(
            c.model,
            func.count().label("calls"),
            func.sum(c.prompt_tokens).label("prompt"),
            func.sum(c.completion_tokens).label("completion"),
            COST.label("total"),
        )
        rows = await self._all(query.where(*_in(window)).group_by(c.model).order_by(COST.desc()))
        return [
            ModelSpend(r.model, r.calls, int(r.prompt), int(r.completion), Decimal(r.total))
            for r in rows
        ]

    async def by_step(self, window: TimeRange) -> list[StepSpend]:
        avg = func.coalesce(func.avg(c.latency_ms), 0).label("avg_ms")
        query = select(c.step, func.count().label("calls"), COST.label("total"), avg)
        rows = await self._all(query.where(*_in(window)).group_by(c.step).order_by(COST.desc()))
        return [StepSpend(r.step, r.calls, Decimal(r.total), round(r.avg_ms)) for r in rows]

    async def calls(self, query: CallFilter) -> list[CallRow]:
        stmt = select(*(col for col in llm_calls.columns if col.name not in HIDDEN))
        if query.before_id is not None:
            stmt = stmt.where(c.id < query.before_id)
        if query.model:
            stmt = stmt.where(c.model == query.model)
        if query.step:
            stmt = stmt.where(c.step == query.step)
        rows = await self._all(stmt.order_by(c.id.desc()).limit(query.limit))
        return [CallRow(**r._mapping) for r in rows]
