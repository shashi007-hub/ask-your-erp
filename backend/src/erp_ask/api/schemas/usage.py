"""Usage DTOs. Money is a JSON number (INR); Decimal is converted at this boundary."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class BudgetIO(BaseModel):
    monthly_inr: float = Field(ge=0, le=10_000_000)
    hard_stop: bool


class BudgetUsageOut(BaseModel):
    monthly_inr: float
    used_inr: float
    used_pct: float
    hard_stop: bool
    projected_inr: float = 0.0


class UsageSummaryOut(BaseModel):
    total_inr: float
    calls: int
    prompt_tokens: int
    completion_tokens: int
    estimated_share: float
    avg_per_question_inr: float
    index_inr: float = 0.0
    eval_inr: float = 0.0
    budget: BudgetUsageOut


class DayOut(BaseModel):
    date: date
    total_inr: float
    calls: int


class DailyOut(BaseModel):
    days: list[DayOut]


class ModelSpendOut(BaseModel):
    model: str
    calls: int
    prompt_tokens: int
    completion_tokens: int
    total_inr: float


class ByModelOut(BaseModel):
    items: list[ModelSpendOut]


class StepSpendOut(BaseModel):
    step: str
    calls: int
    total_inr: float
    avg_latency_ms: int


class ByStepOut(BaseModel):
    items: list[StepSpendOut]


class LlmCallOut(BaseModel):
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
    cost_inr: float
    latency_ms: int
    prompt_version: str | None


class CallsOut(BaseModel):
    items: list[LlmCallOut]
    next_cursor: str | None
