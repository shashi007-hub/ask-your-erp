"""ReadOnlyExecutor against the live Odoo DB (compose stack). Run: make test-integration"""

from collections.abc import AsyncIterator

import pytest

from erp_ask.domain.errors import QueryTimeoutError, SqlExecutionError
from erp_ask.persistence.db import create_erp_engine
from erp_ask.settings import Settings
from erp_ask.sql.executor import ReadOnlyExecutor
from erp_ask.sql.validator import SqlPolicy, ValidatedSql, validate

pytestmark = pytest.mark.integration


@pytest.fixture
async def executor() -> AsyncIterator[ReadOnlyExecutor]:
    engine = create_erp_engine(Settings(erp_db_host="localhost", erp_db_port=5433))
    yield ReadOnlyExecutor(engine, timeout_ms=500)
    await engine.dispose()


def raw(sql: str, limit: int = 100) -> ValidatedSql:
    """Bypasses the validator on purpose: the DB role must still hold the line."""
    return ValidatedSql(sql=sql, tables=(), limit=limit, capped=False)


async def test_runs_a_validated_query_with_percent_signs(executor: ReadOnlyExecutor) -> None:
    query = validate("SELECT name FROM res_partner WHERE name::text LIKE '%a%'", SqlPolicy(1000))
    result = await executor.run(query)
    assert result.columns == ("name",)
    assert result.row_count > 0


async def test_flags_truncation_when_the_cap_is_hit(executor: ReadOnlyExecutor) -> None:
    result = await executor.run(validate("SELECT id FROM res_partner", SqlPolicy(max_rows=3)))
    assert result.row_count == 3
    assert result.truncated


async def test_stops_slow_queries(executor: ReadOnlyExecutor) -> None:
    with pytest.raises(QueryTimeoutError):
        await executor.run(raw("SELECT pg_sleep(2)"))


async def test_db_refuses_writes_even_without_the_validator(executor: ReadOnlyExecutor) -> None:
    with pytest.raises(SqlExecutionError):
        await executor.run(raw("DELETE FROM res_partner WHERE id = -1 RETURNING id"))


async def test_reports_sql_errors_for_a_retry(executor: ReadOnlyExecutor) -> None:
    with pytest.raises(SqlExecutionError, match="no_such_column"):
        await executor.run(raw("SELECT no_such_column FROM res_partner"))


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT password FROM res_users",
        "SELECT * FROM res_users",  # star would include the hash
        "SELECT value FROM ir_config_parameter",  # database.secret lives here
        "SELECT access_token FROM sale_order",
    ],
)
async def test_db_hides_secrets_from_the_reader_role(executor: ReadOnlyExecutor, sql: str) -> None:
    with pytest.raises(SqlExecutionError):
        await executor.run(raw(sql))


async def test_non_secret_columns_of_guarded_tables_stay_readable(
    executor: ReadOnlyExecutor,
) -> None:
    result = await executor.run(raw("SELECT id, login, partner_id FROM res_users"))
    assert result.row_count > 0
