"""Proves the ERP role cannot write, even if the validator were bypassed.

Needs the compose stack (odoo-db on localhost:5433) and .env. Run: make test-integration
"""

from collections.abc import Iterator

import psycopg
import pytest

from erp_ask.persistence.db import erp_readonly_url
from erp_ask.settings import Settings

pytestmark = pytest.mark.integration

WRITES = [
    'INSERT INTO res_country_group (name) VALUES (\'{"en_US": "x"}\')',
    "UPDATE res_partner SET name = name WHERE id = 1",
    "DELETE FROM res_partner WHERE id = -1",
    "CREATE TABLE hack (i int)",
    "DROP TABLE res_partner",
]


@pytest.fixture
def conn() -> Iterator[psycopg.Connection]:
    settings = Settings(erp_db_host="localhost", erp_db_port=5433)
    url = erp_readonly_url(settings).set(drivername="postgresql")
    with psycopg.connect(url.render_as_string(hide_password=False), autocommit=True) as c:
        yield c


def test_reader_can_select(conn: psycopg.Connection) -> None:
    row = conn.execute("SELECT count(*) FROM res_partner").fetchone()
    assert row is not None and row[0] > 0


@pytest.mark.parametrize("sql", WRITES)
def test_reader_cannot_write(conn: psycopg.Connection, sql: str) -> None:
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        conn.execute(sql)


def test_privileges_block_writes_even_in_read_write_transaction(conn: psycopg.Connection) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute("SET TRANSACTION READ WRITE")
        conn.execute("UPDATE res_partner SET name = name WHERE id = 1")
