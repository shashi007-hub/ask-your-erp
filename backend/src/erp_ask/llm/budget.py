"""Budget guard: with hard stop on, no new LLM call once month-to-date spend reaches the budget."""

from datetime import datetime

import structlog

from erp_ask.domain.errors import BudgetExceededError
from erp_ask.domain.ports import BudgetRepository, Clock, LlmCallRepository

log = structlog.get_logger(__name__)


def month_start(now: datetime) -> datetime:
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class BudgetGuard:
    def __init__(self, budget: BudgetRepository, calls: LlmCallRepository, clock: Clock) -> None:
        self._budget = budget
        self._calls = calls
        self._clock = clock

    async def ensure_available(self) -> None:
        budget = await self._budget.get()
        if budget is None or not budget.hard_stop:
            return
        spent = await self._calls.total_cost_since(month_start(self._clock.now()))
        if spent >= budget.monthly_inr:
            log.warning("budget_exceeded", spent_inr=str(spent), budget_inr=str(budget.monthly_inr))
            raise BudgetExceededError(
                f"Monthly LLM budget of ₹{budget.monthly_inr} reached. Raise it on the Spend page."
            )
