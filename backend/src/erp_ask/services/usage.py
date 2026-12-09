"""LLM expense tracker: spend summaries, breakdowns, recent calls and the budget."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from erp_ask.domain.errors import DomainError
from erp_ask.domain.models import BudgetSettings
from erp_ask.domain.ports import BudgetRepository, Clock
from erp_ask.domain.usage import (
    CallFilter,
    CallRow,
    DaySpend,
    ModelSpend,
    StepSpend,
    TimeRange,
    UsageQueries,
    UsageTotals,
)
from erp_ask.llm.budget import month_start

MAX_RANGE_DAYS = 366


class InvalidRangeError(DomainError):
    code = "validation_error"


@dataclass(frozen=True)
class BudgetStatus:
    settings: BudgetSettings
    used_inr: Decimal
    projected_inr: Decimal = Decimal(0)  # month-end at this month's daily rate so far

    @property
    def used_pct(self) -> float:
        if self.settings.monthly_inr <= 0:
            return 100.0 if self.used_inr > 0 else 0.0
        return float(self.used_inr / self.settings.monthly_inr * 100)


@dataclass(frozen=True)
class UsageSummary:
    totals: UsageTotals
    budget: BudgetStatus

    @property
    def estimated_share(self) -> float:
        return self.totals.estimated_calls / self.totals.calls if self.totals.calls else 0.0

    @property
    def avg_per_question_inr(self) -> Decimal:
        t = self.totals
        return t.question_cost_inr / t.questions if t.questions else Decimal(0)


def _day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


class UsageService:
    def __init__(self, queries: UsageQueries, budget: BudgetRepository, clock: Clock) -> None:
        self._q = queries
        self._budget = budget
        self._clock = clock

    def window(self, start: date | None, end: date | None) -> TimeRange:
        """Inclusive dates -> [start, end+1day). Defaults to month-to-date."""
        today = self._clock.now().date()
        first = start or month_start(self._clock.now()).date()
        last = end or today
        if first > last or (last - first).days > MAX_RANGE_DAYS:
            raise InvalidRangeError("'from' must be on or before 'to', at most a year apart.")
        return TimeRange(_day_start(first), _day_start(last + timedelta(days=1)))

    async def budget_status(self) -> BudgetStatus:
        settings = await self._budget.get() or BudgetSettings(Decimal(0), False)
        now = self._clock.now()
        start = month_start(now)
        month = await self._q.totals(TimeRange(start, now + timedelta(seconds=1)))
        return BudgetStatus(settings, month.total_inr, project_month_end(month.total_inr, now))

    async def summary(self, window: TimeRange) -> UsageSummary:
        return UsageSummary(totals=await self._q.totals(window), budget=await self.budget_status())

    async def daily(self, window: TimeRange) -> list[DaySpend]:
        """One entry per day in the window; days without calls are zero."""
        found = {d.day: d for d in await self._q.daily(window)}
        days, day = [], window.start.date()
        while day < window.end.date():
            days.append(found.get(day, DaySpend(day=day, total_inr=Decimal(0), calls=0)))
            day += timedelta(days=1)
        return days

    async def by_model(self, window: TimeRange) -> list[ModelSpend]:
        return await self._q.by_model(window)

    async def by_step(self, window: TimeRange) -> list[StepSpend]:
        return await self._q.by_step(window)

    async def calls(self, query: CallFilter) -> tuple[list[CallRow], str | None]:
        """Newest first. The cursor is the id of the last row returned."""
        rows = await self._q.calls(query)
        next_cursor = str(rows[-1].id) if len(rows) == query.limit else None
        return rows, next_cursor

    async def update_budget(self, settings: BudgetSettings) -> BudgetSettings:
        await self._budget.save(settings)
        return settings


def project_month_end(used: Decimal, now: datetime) -> Decimal:
    """Linear projection: spend per elapsed day (at least one) times the days in the month."""
    start = month_start(now)
    days_in_month = ((start + timedelta(days=32)).replace(day=1) - start).days
    elapsed = max((now - start).total_seconds() / 86400, 1.0)
    return (used / Decimal(str(elapsed)) * days_in_month).quantize(Decimal("0.0001"))
