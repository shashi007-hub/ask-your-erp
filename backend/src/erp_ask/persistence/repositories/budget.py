from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.models import BudgetSettings
from erp_ask.persistence.tables import budget_settings


class SqlBudgetRepository:
    """The budget is a single row (id = 1)."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def get(self) -> BudgetSettings | None:
        async with self._engine.connect() as conn:
            row = (await conn.execute(select(budget_settings))).first()
        return BudgetSettings(monthly_inr=row.monthly_inr, hard_stop=row.hard_stop) if row else None

    async def save(self, budget: BudgetSettings) -> None:
        values = {"id": 1, "monthly_inr": budget.monthly_inr, "hard_stop": budget.hard_stop}
        stmt = insert(budget_settings).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=["id"],
            set_={
                "monthly_inr": budget.monthly_inr,
                "hard_stop": budget.hard_stop,
                "updated_at": func.now(),
            },
        )
        async with self._engine.begin() as conn:
            await conn.execute(stmt)
