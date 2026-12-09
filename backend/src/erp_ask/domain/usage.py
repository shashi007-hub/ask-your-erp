"""Read models for the LLM expense tracker (aggregates over llm_calls)."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class TimeRange:
    """Half-open [start, end) in UTC."""

    start: datetime
    end: datetime


@dataclass(frozen=True)
class UsageTotals:
    total_inr: Decimal
    calls: int
    prompt_tokens: int
    completion_tokens: int
    estimated_calls: int
    questions: int  # distinct question ids among the calls
    question_cost_inr: Decimal  # cost of calls that belong to a question
    index_cost_inr: Decimal = Decimal(0)  # cost of index jobs (describing tables), not questions
    eval_cost_inr: Decimal = Decimal(0)  # eval runs: real money, but not app questions


@dataclass(frozen=True)
class DaySpend:
    day: date
    total_inr: Decimal
    calls: int


@dataclass(frozen=True)
class ModelSpend:
    model: str
    calls: int
    prompt_tokens: int
    completion_tokens: int
    total_inr: Decimal


@dataclass(frozen=True)
class StepSpend:
    step: str
    calls: int
    total_inr: Decimal
    avg_latency_ms: int


@dataclass(frozen=True)
class CallRow:
    id: int
    at: datetime
    model: str
    step: str
    question_id: UUID | None
    prompt_tokens: int
    completion_tokens: int
    cached_tokens: int
    reasoning_tokens: int
    tokens_estimated: bool
    cost_inr: Decimal
    latency_ms: int
    prompt_version: str | None


@dataclass(frozen=True)
class CallFilter:
    limit: int = 50
    before_id: int | None = None
    model: str | None = None
    step: str | None = None


class UsageQueries(Protocol):
    async def totals(self, window: TimeRange) -> UsageTotals: ...
    async def daily(self, window: TimeRange) -> list[DaySpend]: ...
    async def by_model(self, window: TimeRange) -> list[ModelSpend]: ...
    async def by_step(self, window: TimeRange) -> list[StepSpend]: ...
    async def calls(self, query: CallFilter) -> list[CallRow]: ...
