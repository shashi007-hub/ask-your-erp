from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, insert, select
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.models import LlmCall
from erp_ask.persistence.tables import llm_calls


class SqlLlmCallRepository:
    def __init__(self, engine: AsyncEngine, source: str = "app") -> None:
        self._engine = engine
        self._source = source  # "eval" for eval CLIs, so Spend can tell real use from test runs

    async def add(self, call: LlmCall) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(insert(llm_calls).values(**asdict(call), source=self._source))

    async def total_cost_since(self, since: datetime) -> Decimal:
        query = select(func.coalesce(func.sum(llm_calls.c.cost_inr), 0)).where(
            llm_calls.c.at >= since
        )
        async with self._engine.connect() as conn:
            total = (await conn.execute(query)).scalar_one()
        return Decimal(total)

    async def for_question(self, question_id: UUID) -> tuple[float, int, int]:
        """(₹, prompt tokens, completion tokens) spent on one question so far."""
        c = llm_calls.c
        query = select(
            func.coalesce(func.sum(c.cost_inr), 0),
            func.coalesce(func.sum(c.prompt_tokens), 0),
            func.coalesce(func.sum(c.completion_tokens), 0),
        ).where(c.question_id == question_id)
        async with self._engine.connect() as conn:
            cost, prompt, completion = (await conn.execute(query)).one()
        return float(cost), int(prompt), int(completion)

    async def for_index_job(self, job_id: UUID) -> float:
        """₹ spent by one index job (describing tables)."""
        query = select(func.coalesce(func.sum(llm_calls.c.cost_inr), 0)).where(
            llm_calls.c.index_job_id == job_id
        )
        async with self._engine.connect() as conn:
            return float((await conn.execute(query)).scalar_one())
