import asyncio
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import pytest

from erp_ask.domain.errors import RateLimitedError
from erp_ask.llm.budget import BudgetGuard
from erp_ask.pipeline.config import PipelineConfig
from erp_ask.services.event_broker import EventBroker
from erp_ask.services.questions import QuestionService, QuestionServiceDeps
from tests.fakes import FakeClock, memory_repositories


async def test_only_so_many_questions_run_at_once(
    clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = asyncio.Event()

    async def slow_run(*_: object) -> None:
        await release.wait()

    monkeypatch.setattr(QuestionService, "_run", slow_run)
    repos = memory_repositories()
    pipeline = SimpleNamespace(schema=SimpleNamespace(retriever=lambda _: None))
    config = cast(PipelineConfig, SimpleNamespace(name="app"))
    guard = BudgetGuard(repos.budget, repos.llm_calls, clock)
    deps = QuestionServiceDeps(
        repos.questions, EventBroker(), cast(Any, pipeline), {"app": config}, "app", guard, clock, 2
    )
    service, user = QuestionService(deps), uuid4()

    results = await asyncio.gather(
        *(service.ask(user, "How many?") for _ in range(3)), return_exceptions=True
    )
    assert sum(isinstance(r, RateLimitedError) for r in results) == 1
    release.set()
    await asyncio.sleep(0.01)
    await service.ask(user, "How many?")  # finished questions free their slot
