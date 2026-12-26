"""Runs a suite through the real pipeline (metered LLM, read-only executor) and scores it."""

import asyncio
import time
from uuid import UUID, uuid4

import structlog

from erp_ask.domain.results import Row
from erp_ask.eval.scoring import QuestionScore, RunFacts, score
from erp_ask.eval.suite import EvalQuestion
from erp_ask.pipeline.config import PipelineConfig
from erp_ask.pipeline.events import PipelineEvent
from erp_ask.pipeline.factory import PipelineDeps, new_context, run_question
from erp_ask.sql.validator import SqlPolicy, validate

log = structlog.get_logger()


class ListSink:
    def __init__(self) -> None:
        self.events: list[PipelineEvent] = []

    async def emit(self, question_id: UUID, event: PipelineEvent) -> None:
        self.events.append(event)

    def error(self) -> str | None:
        found = self._last_error()
        return str(found.data.get("message")) if found else None

    def error_code(self) -> str | None:
        found = self._last_error()
        return str(found.data.get("code")) if found else None

    def _last_error(self) -> PipelineEvent | None:
        return next((e for e in reversed(self.events) if e.type == "error"), None)


async def gold_rows(q: EvalQuestion, deps: PipelineDeps) -> list[Row] | None:
    if not q.gold_sql:
        return None
    policy = SqlPolicy(max_rows=deps.policy.max_rows)
    return list((await deps.executor.run(validate(q.gold_sql, policy))).rows)


async def evaluate_once(
    questions: list[EvalQuestion], config: PipelineConfig, deps: PipelineDeps, concurrency: int = 1
) -> list[QuestionScore]:
    limit = asyncio.Semaphore(concurrency)

    async def one(q: EvalQuestion) -> QuestionScore:
        async with limit:
            ctx, sink, started = new_context(uuid4(), q.question), ListSink(), time.perf_counter()
            status = await run_question(deps, config, ctx, sink)
            latency = int((time.perf_counter() - started) * 1000)
            # Gold runs right after the prediction: questions like "past due" depend on today.
            gold = await gold_rows(q, deps)
            cost, _, _ = await deps.costs.for_question(ctx.question_id)
            result = score(q, ctx, RunFacts(status, sink.error(), cost, latency), gold)
            log.info("eval_question", id=q.id, correct=result.correct, failure=result.failure)
            return result

    return list(await asyncio.gather(*(one(q) for q in questions)))
