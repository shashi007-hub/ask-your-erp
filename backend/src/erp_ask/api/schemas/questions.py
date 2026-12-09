from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from erp_ask.domain.questions import QuestionRecord


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    config: str = Field(default="default", max_length=64, pattern=r"^[a-z0-9_]+$")


class QuestionCreatedOut(BaseModel):
    question_id: UUID


class FeedbackIn(BaseModel):
    rating: int = Field(ge=-1, le=1)
    comment: str | None = Field(default=None, max_length=1000)


class TableRefOut(BaseModel):
    name: str
    score: float | None = None
    reason: str = "retrieved"


class QuestionSummaryOut(BaseModel):
    id: UUID
    question: str
    status: str
    cost_inr: float | None = None
    latency_ms: int | None = None
    created_at: datetime


class QuestionDetailOut(QuestionSummaryOut):
    sql: str | None = None
    tables: list[TableRefOut] = []
    answer: str | None = None
    assumptions: list[str] = []
    row_count: int | None = None
    error: str | None = None
    config: str = "default"
    columns: list[dict[str, object]] | None = None
    rows: list[list[object]] | None = None
    truncated: bool = False


class QuestionPageOut(BaseModel):
    items: list[QuestionSummaryOut]
    next_cursor: str | None


def summary_out(r: QuestionRecord) -> QuestionSummaryOut:
    o = r.outcome
    cost = float(o.cost_inr) if o and o.cost_inr is not None else None
    return QuestionSummaryOut(
        id=r.id,
        question=r.question,
        status=r.status,
        cost_inr=cost,
        latency_ms=o.latency_ms if o else None,
        created_at=r.created_at,
    )


def detail_out(r: QuestionRecord) -> QuestionDetailOut:
    o = r.outcome
    base = summary_out(r).model_dump()
    if o is None:
        return QuestionDetailOut(**base)
    return QuestionDetailOut(
        **base,
        sql=o.sql,
        tables=[TableRefOut.model_validate(t) for t in o.tables],
        answer=o.answer,
        assumptions=o.assumptions,
        row_count=o.row_count,
        error=o.error,
        config=r.config,
        columns=o.columns,
        rows=o.rows,
        truncated=o.truncated,
    )
