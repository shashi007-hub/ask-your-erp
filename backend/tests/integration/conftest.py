"""A throwaway `app_test` database in the compose app-db (localhost:5434), rebuilt per test."""

from collections.abc import AsyncIterator

import psycopg
import pytest
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from erp_ask.persistence import card_tables, question_tables  # noqa: F401  (registers tables)
from erp_ask.persistence.tables import metadata
from erp_ask.settings import Settings

TEST_DB = "app_test"


def _ensure_test_db() -> str:
    url = make_url(Settings().app_database_url.get_secret_value()).set(host="localhost", port=5434)
    admin = url.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(admin, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{TEST_DB}"')
    return url.set(database=TEST_DB).render_as_string(hide_password=False)


@pytest.fixture
async def app_test_db() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(_ensure_test_db())
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(metadata.drop_all)
        await conn.run_sync(metadata.create_all)
    yield engine
    await engine.dispose()
