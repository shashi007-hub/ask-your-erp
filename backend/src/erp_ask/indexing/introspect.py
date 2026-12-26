"""Reads tables, columns, comments and foreign keys of the ERP `public` schema (read-only role).

Only what the reader role may SELECT is visible: secret tables and columns are not granted, so they
never reach a card or a prompt (infra/sql/erp_reader.sql).
"""

from collections import defaultdict

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.schema import SchemaCatalog, SchemaColumn, SchemaTable

COLUMNS_SQL = text("""
    -- pg_catalog, not information_schema: same rows and type names, ~60 ms instead of >10 s.
    -- Only columns the reader may SELECT are listed (secret columns are not granted).
    SELECT c.relname, a.attname, format_type(a.atttypid, NULL), col_description(c.oid, a.attnum)
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    JOIN pg_attribute a ON a.attrelid = c.oid
    WHERE n.nspname = 'public' AND c.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped
      AND has_column_privilege(c.oid, a.attnum, 'SELECT')
    ORDER BY c.relname, a.attnum
""")

TABLES_SQL = text("""
    SELECT c.relname, obj_description(c.oid, 'pg_class'), c.reltuples::bigint
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind = 'r'
""")

FOREIGN_KEYS_SQL = text("""
    SELECT src.relname, att.attname, dst.relname, ref.attname
    FROM pg_constraint con
    JOIN pg_class src ON src.oid = con.conrelid
    JOIN pg_class dst ON dst.oid = con.confrelid
    JOIN pg_namespace ns ON ns.oid = src.relnamespace
    JOIN pg_attribute att ON att.attrelid = con.conrelid AND att.attnum = con.conkey[1]
    JOIN pg_attribute ref ON ref.attrelid = con.confrelid AND ref.attnum = con.confkey[1]
    WHERE con.contype = 'f' AND ns.nspname = 'public' AND array_length(con.conkey, 1) = 1
""")

Samples = dict[tuple[str, str], tuple[str, ...]]
Helps = dict[tuple[str, str], str]
JsonKeys = dict[tuple[str, str], tuple[str, ...]]


async def load_catalog(
    engine: AsyncEngine,
    samples: Samples | None = None,
    helps: Helps | None = None,
    json_keys: JsonKeys | None = None,
) -> SchemaCatalog:
    async with engine.connect() as conn:
        columns = (await conn.execute(COLUMNS_SQL)).all()
        tables = {
            name: (label, rows) for name, label, rows in (await conn.execute(TABLES_SQL)).all()
        }
        fks = (await conn.execute(FOREIGN_KEYS_SQL)).all()
    refs = {(table, column): (target, key) for table, column, target, key in fks}
    samples, helps, json_keys = samples or {}, helps or {}, json_keys or {}
    by_table: dict[str, list[SchemaColumn]] = defaultdict(list)
    for table, column, data_type, label in columns:
        key = (table, column)
        target, ref_column = refs.get(key, (None, "id"))
        by_table[table].append(
            SchemaColumn(
                column,
                data_type,
                target,
                label or None,
                samples.get(key, ()),
                helps.get(key),
                ref_column,
                json_keys.get(key, ()),
            )
        )
    return SchemaCatalog(
        tuple(
            SchemaTable(name, tuple(cols), *_table_meta(tables.get(name)))
            for name, cols in by_table.items()
        )
    )


def _table_meta(meta: tuple[str | None, int] | None) -> tuple[str | None, int]:
    if meta is None:
        return None, -1
    label, rows = meta
    return (label or None), int(rows)
