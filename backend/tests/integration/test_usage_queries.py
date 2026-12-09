"""The real SQL aggregates against Postgres. Run: make test-integration"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.models import LlmCall
from erp_ask.domain.usage import CallFilter, TimeRange
from erp_ask.persistence.repositories.llm_calls import SqlLlmCallRepository
from erp_ask.persistence.repositories.usage import SqlUsageQueries

pytestmark = pytest.mark.integration
NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def call(
    model: str, step: str, cost: str, at: datetime, qid: uuid.UUID | None = None, **kw: int
) -> LlmCall:
    return LlmCall(
        step=step,
        model=model,
        prompt_tokens=100,
        completion_tokens=10,
        cached_tokens=0,
        reasoning_tokens=0,
        tokens_estimated=bool(kw.get("estimated", False)),
        cost_inr=Decimal(cost),
        latency_ms=kw.get("ms", 100),
        at=at,
        question_id=qid,
    )


async def test_aggregates_match_inserted_calls(app_test_db: AsyncEngine) -> None:
    calls, usage = SqlLlmCallRepository(app_test_db), SqlUsageQueries(app_test_db)
    qid = uuid.uuid4()
    for c in (
        call("a", "generate_sql", "0.10", NOW, qid=qid, ms=200),
        call("a", "generate_sql", "0.10", NOW, qid=qid, ms=400),
        call("b", "summarize", "0.05", NOW, estimated=1),
        call("b", "summarize", "9.99", NOW - timedelta(days=40)),  # outside the window
    ):
        await calls.add(c)
    eval_calls = SqlLlmCallRepository(app_test_db, source="eval")
    await eval_calls.add(call("a", "generate_sql", "1.00", NOW, qid=uuid.uuid4()))
    window = TimeRange(NOW - timedelta(days=1), NOW + timedelta(days=1))

    totals = await usage.totals(window)
    assert (totals.total_inr, totals.calls, totals.estimated_calls) == (Decimal("1.25"), 4, 1)
    # Eval calls count as spend, but not as app questions.
    assert (totals.questions, totals.question_cost_inr) == (1, Decimal("0.20"))
    assert totals.eval_cost_inr == Decimal("1.00")
    assert [(d.day, d.calls) for d in await usage.daily(window)] == [(NOW.date(), 4)]
    assert [(m.model, m.calls) for m in await usage.by_model(window)] == [("a", 3), ("b", 1)]
    step = (await usage.by_step(window))[0]
    assert (step.step, step.avg_latency_ms) == ("generate_sql", 233)
    assert await calls.total_cost_since(NOW - timedelta(days=60)) == Decimal("11.24")

    newest = await usage.calls(CallFilter(limit=2, model="b"))
    assert [r.cost_inr for r in newest] == [Decimal("9.99"), Decimal("0.05")]
