"""Budget guard: no new LLM call once today's cap or the month's budget (hard stop) is spent."""

from datetime import datetime
from decimal import Decimal

import structlog

from erp_ask.domain.errors import BudgetExceededError
from erp_ask.domain.ports import BudgetRepository, Clock, LlmCallRepository

log = structlog.get_logger(__name__)


def month_start(now: datetime) -> datetime:
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class BudgetGuard:
    def __init__(
        self,
        budget: BudgetRepository,
        calls: LlmCallRepository,
        clock: Clock,
        daily_inr: Decimal = Decimal(0),  # 0 = no daily cap
    ) -> None:
        self._budget = budget
        self._calls = calls
        self._clock = clock
        self._daily_inr = daily_inr

    async def ensure_available(self) -> None:
        await self._check_today()
        budget = await self._budget.get()
        if budget is None or not budget.hard_stop:
            return
        spent = await self._calls.total_cost_since(month_start(self._clock.now()))
        if spent >= budget.monthly_inr:
            log.warning("budget_exceeded", spent_inr=str(spent), budget_inr=str(budget.monthly_inr))
            raise BudgetExceededError(
                f"Monthly LLM budget of ₹{budget.monthly_inr} reached. Raise it on the Spend page."
            )

    async def _check_today(self) -> None:
        if self._daily_inr <= 0:
            return
        day_start = self._clock.now().replace(hour=0, minute=0, second=0, microsecond=0)
        spent = await self._calls.total_cost_since(day_start)
        if spent >= self._daily_inr:
            log.warning("daily_budget_exceeded", spent_inr=str(spent))
            raise BudgetExceededError("Today's LLM budget is used up. Try again tomorrow.")
