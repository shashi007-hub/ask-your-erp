"""/api/usage: the LLM expense tracker. Read endpoints need a session; PUT also needs CSRF."""

from dataclasses import asdict
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from erp_ask.api.deps import CsrfPrincipalDep, PrincipalDep, get_container
from erp_ask.api.schemas.usage import (
    BudgetIO,
    BudgetUsageOut,
    ByModelOut,
    ByStepOut,
    CallsOut,
    DailyOut,
    DayOut,
    LlmCallOut,
    ModelSpendOut,
    StepSpendOut,
    UsageSummaryOut,
)
from erp_ask.container import Container
from erp_ask.domain.models import BudgetSettings
from erp_ask.domain.usage import CallFilter, TimeRange
from erp_ask.services.usage import UsageService

router = APIRouter(prefix="/usage", tags=["usage"])


def get_usage_service(container: Annotated[Container, Depends(get_container)]) -> UsageService:
    return container.usage


Service = Annotated[UsageService, Depends(get_usage_service)]


def get_window(
    service: Service,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
) -> TimeRange:
    return service.window(start, end)


Window = Annotated[TimeRange, Depends(get_window)]


@router.get("/summary")
async def summary(_: PrincipalDep, service: Service, window: Window) -> UsageSummaryOut:
    s = await service.summary(window)
    t, b = s.totals, s.budget
    return UsageSummaryOut(
        total_inr=float(t.total_inr),
        calls=t.calls,
        prompt_tokens=t.prompt_tokens,
        completion_tokens=t.completion_tokens,
        estimated_share=s.estimated_share,
        avg_per_question_inr=float(s.avg_per_question_inr),
        index_inr=float(t.index_cost_inr),
        eval_inr=float(t.eval_cost_inr),
        budget=BudgetUsageOut(
            monthly_inr=float(b.settings.monthly_inr),
            used_inr=float(b.used_inr),
            used_pct=round(b.used_pct, 2),
            hard_stop=b.settings.hard_stop,
            projected_inr=float(b.projected_inr),
        ),
    )


@router.get("/daily")
async def daily(_: PrincipalDep, service: Service, window: Window) -> DailyOut:
    days = await service.daily(window)
    return DailyOut(
        days=[DayOut(date=d.day, total_inr=float(d.total_inr), calls=d.calls) for d in days]
    )


@router.get("/by-model")
async def by_model(_: PrincipalDep, service: Service, window: Window) -> ByModelOut:
    items = await service.by_model(window)
    return ByModelOut(items=[ModelSpendOut.model_validate(asdict(m)) for m in items])


@router.get("/by-step")
async def by_step(_: PrincipalDep, service: Service, window: Window) -> ByStepOut:
    items = await service.by_step(window)
    return ByStepOut(items=[StepSpendOut.model_validate(asdict(s)) for s in items])


@router.get("/calls")
async def calls(
    _: PrincipalDep,
    service: Service,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[int | None, Query(ge=1)] = None,
    model: str | None = None,
    step: str | None = None,
) -> CallsOut:
    rows, next_cursor = await service.calls(CallFilter(limit, cursor, model, step))
    return CallsOut(
        items=[LlmCallOut.model_validate(asdict(r)) for r in rows], next_cursor=next_cursor
    )


@router.get("/budget")
async def get_budget(_: PrincipalDep, service: Service) -> BudgetIO:
    status = await service.budget_status()
    return BudgetIO(
        monthly_inr=float(status.settings.monthly_inr), hard_stop=status.settings.hard_stop
    )


@router.put("/budget")
async def put_budget(_: CsrfPrincipalDep, service: Service, body: BudgetIO) -> BudgetIO:
    saved = await service.update_budget(
        BudgetSettings(monthly_inr=Decimal(str(body.monthly_inr)), hard_stop=body.hard_stop)
    )
    return BudgetIO(monthly_inr=float(saved.monthly_inr), hard_stop=saved.hard_stop)
