"""One external-benchmark question through the real pipeline (BIRD, LiveSQLBench): what came back,
what it cost, and whether the LLM provider rather than the system failed it."""

import asyncio
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4

import structlog

from erp_ask.eval.runner import ListSink
from erp_ask.pipeline.config import PipelineConfig
from erp_ask.pipeline.factory import PipelineDeps, new_context, run_question

log = structlog.get_logger()
Row = tuple[object, ...]


@dataclass(frozen=True)
class BenchAnswer:
    status: str  # answered | refused | failed
    rows: list[Row]
    executed: bool  # SQL ran and the result was not cut at the row cap
    valid_sql: bool  # SQL passed the validator and ran
    tables: frozenset[str]  # tables the SQL writer was shown (lower case)
    attempts: int
    cost_inr: float
    latency_ms: int
    sql: str | None
    error: str | None
    error_code: str | None

    @property
    def provider_failed(self) -> bool:
        """The LLM provider, not the system, failed this question: rerun it, don't score it."""
        return self.error_code == "llm_unavailable"


async def answer(question: str, config: PipelineConfig, deps: PipelineDeps) -> BenchAnswer:
    ctx, sink, started = new_context(uuid4(), question), ListSink(), time.perf_counter()
    try:
        status = await run_question(deps, config, ctx, sink)
    except Exception as err:  # one broken question must not stop a 2,000-question run
        log.warning("bench_question_crashed", error=type(err).__name__)
        status = "failed"
    latency = int((time.perf_counter() - started) * 1000)
    cost, _, _ = await deps.costs.for_question(ctx.question_id)
    return BenchAnswer(
        status=status,
        rows=list(ctx.result.rows) if ctx.result else [],
        executed=ctx.result is not None and not ctx.result.truncated,
        valid_sql=ctx.result is not None,
        tables=frozenset(s.table.name.lower() for s in ctx.tables),
        attempts=ctx.attempt,
        cost_inr=cost,
        latency_ms=latency,
        sql=ctx.validated.sql if ctx.validated else ctx.sql,
        error=sink.error(),
        error_code=sink.error_code(),
    )


class Scored(Protocol):
    @property
    def provider_failed(self) -> bool: ...


async def run_all[T, S: Scored](
    items: Sequence[T],
    score: Callable[[T], Awaitable[S]],
    concurrency: int,
    on_score: Callable[[S], None],
) -> list[S]:
    """Scores items a few at a time; each result goes to on_score as soon as it is ready, so a
    stopped run loses nothing. Questions the LLM provider failed (rate limit, outage) are not
    passed on: a rerun retries them."""
    limit = asyncio.Semaphore(concurrency)

    async def one(item: T) -> S:
        async with limit:
            result = await score(item)
            if not result.provider_failed:
                on_score(result)
            return result

    return list(await asyncio.gather(*(one(item) for item in items)))
