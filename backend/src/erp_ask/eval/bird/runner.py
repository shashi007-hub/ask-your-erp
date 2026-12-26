"""Runs BIRD questions through the real pipeline of one database; scores them against gold rows."""

from collections.abc import Callable

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.eval.bench_answer import answer, run_all
from erp_ask.eval.bird.scoring import BirdScore, lenient_match, strict_match
from erp_ask.eval.bird.suite import BirdQuestion
from erp_ask.pipeline.config import PipelineConfig
from erp_ask.pipeline.factory import PipelineDeps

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
    a = await answer(q.ask(hints), config, deps)
    return BirdScore(
        id=q.id, db_id=q.db_id, difficulty=q.difficulty, config=config.name, hints=hints,
        status=a.status, strict=a.executed and strict_match(gold, a.rows),
        lenient=a.executed and lenient_match(gold, a.rows), valid_sql=a.valid_sql,
        complete_set=set(q.gold_tables) <= a.tables, context_tables=len(a.tables),
        attempts=a.attempts, cost_inr=a.cost_inr, latency_ms=a.latency_ms, sql=a.sql,
        error=a.error, error_code=a.error_code,
    )  # fmt: skip


async def run_many(
    questions: list[tuple[BirdQuestion, GoldRows]],
    config: PipelineConfig,
    hints: bool,
    deps: PipelineDeps,
    concurrency: int,
    on_score: Callable[[BirdScore], None],
) -> list[BirdScore]:
    async def score(item: tuple[BirdQuestion, GoldRows]) -> BirdScore:
        result = await run_one(item[0], config, hints, deps, item[1])
        log.info("bird_question", id=item[0].id, config=config.name, hints=hints, ok=result.strict)
        return result

    return await run_all(questions, score, concurrency, on_score)
