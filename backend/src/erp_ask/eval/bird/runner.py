"""Runs BIRD questions through the real pipeline of one database; scores them against gold rows."""

import asyncio
import time
from uuid import uuid4

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.eval.bird.scoring import BirdScore, lenient_match, strict_match
from erp_ask.eval.bird.suite import BirdQuestion
from erp_ask.eval.runner import ListSink
from erp_ask.pipeline.config import PipelineConfig
from erp_ask.pipeline.factory import PipelineDeps, new_context, run_question

log = structlog.get_logger()
GoldRows = list[tuple[object, ...]]


async def gold_rows(engine: AsyncEngine, sql: str, max_rows: int, timeout_ms: int) -> GoldRows:
    """Gold SQL is BIRD's, not generated: it runs as the read-only role, without our validator."""
    async with engine.connect() as conn:
        await conn.execute(text(f"SET statement_timeout = {int(timeout_ms)}"))
        result = await conn.execute(text(sql.replace(":", r"\:")))
        rows = [tuple(r) for r in result.fetchmany(max_rows + 1)]
        await conn.rollback()
    if len(rows) > max_rows:
        raise ValueError(f"gold returns more than {max_rows} rows")
    return rows


async def run_one(
    q: BirdQuestion, config: PipelineConfig, hints: bool, deps: PipelineDeps, gold: GoldRows
) -> BirdScore:
    ctx, sink, started = new_context(uuid4(), q.ask(hints)), ListSink(), time.perf_counter()
    try:
        status = await run_question(deps, config, ctx, sink)
    except Exception as err:  # one broken question must not stop a 2,000-question run
        log.warning("bird_question_crashed", id=q.id, error=type(err).__name__)
        status = "failed"
    latency = int((time.perf_counter() - started) * 1000)
    cost, _, _ = await deps.costs.for_question(ctx.question_id)
    pred = list(ctx.result.rows) if ctx.result else []
    executed = ctx.result is not None and not ctx.result.truncated
    shown = {s.table.name.lower() for s in ctx.tables}
    return BirdScore(
        id=q.id, db_id=q.db_id, difficulty=q.difficulty, config=config.name, hints=hints,
        status=status, strict=executed and strict_match(gold, pred),
        lenient=executed and lenient_match(gold, pred), valid_sql=ctx.result is not None,
        complete_set=set(q.gold_tables) <= shown, context_tables=len(shown), attempts=ctx.attempt,
        cost_inr=cost, latency_ms=latency,
        sql=ctx.validated.sql if ctx.validated else ctx.sql, error=sink.error(),
    )  # fmt: skip


async def run_many(
    questions: list[tuple[BirdQuestion, GoldRows]],
    config: PipelineConfig,
    hints: bool,
    deps: PipelineDeps,
    concurrency: int,
) -> list[BirdScore]:
    limit = asyncio.Semaphore(concurrency)

    async def one(q: BirdQuestion, gold: GoldRows) -> BirdScore:
        async with limit:
            score = await run_one(q, config, hints, deps, gold)
            log.info("bird_question", id=q.id, config=config.name, hints=hints, ok=score.strict)
            return score

    return list(await asyncio.gather(*(one(q, g) for q, g in questions)))
