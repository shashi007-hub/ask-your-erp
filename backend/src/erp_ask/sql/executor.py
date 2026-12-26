"""Runs validator-approved SQL as the read-only ERP role: read-only txn, timeout, row cap."""

import time

import structlog
from psycopg import errors as pg_errors
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.errors import QueryTimeoutError, SqlExecutionError
from erp_ask.domain.results import ResultSet
from erp_ask.sql.result_size import fit_rows
from erp_ask.sql.validator import ValidatedSql

log = structlog.get_logger()


class ReadOnlyExecutor:
    """Engine logs in as erp_reader (persistence/db.py); the read-only txn is belt and braces."""

    def __init__(self, engine: AsyncEngine, timeout_ms: int) -> None:
        self._engine = engine
        self._timeout_ms = int(timeout_ms)

    async def run(self, query: ValidatedSql) -> ResultSet:
        started = time.perf_counter()
        try:
            async with self._engine.connect() as conn:
                await conn.execute(text("SET TRANSACTION READ ONLY"))
                await conn.execute(text(f"SET LOCAL statement_timeout = {self._timeout_ms}"))
                # The driver formats %-placeholders; the SQL has none, so literal % must be doubled.
                result = await conn.exec_driver_sql(query.sql.replace("%", "%%"))
                columns = tuple(result.keys())
                rows = [tuple(r) for r in result.fetchmany(query.limit + 1)]
                await conn.rollback()
        except DBAPIError as exc:
            raise _domain_error(exc) from exc
        elapsed = int((time.perf_counter() - started) * 1000)
        kept, cut = fit_rows(rows[: query.limit])
        truncated = cut or len(rows) > query.limit
        log.info("sql_executed", rows=len(kept), truncated=truncated, ms=elapsed)
        return ResultSet(columns, tuple(kept), truncated, elapsed)


def _domain_error(exc: DBAPIError) -> Exception:
    if isinstance(exc.orig, pg_errors.QueryCanceled):
        return QueryTimeoutError("The query took too long and was stopped")
    first_line = str(exc.orig).strip().splitlines()[0] if exc.orig else "database error"
    return SqlExecutionError(first_line[:300])
