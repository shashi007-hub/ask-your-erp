"""Allow-list SQL validator: generated SQL runs only after this approves it (docs/09-security.md).

Accepts exactly one read-only query (SELECT / WITH / UNION of selects) over allow-listed schemas,
rejects writes anywhere in the tree (incl. data-modifying CTEs, SELECT INTO, FOR UPDATE), rejects
dangerous functions and system catalogs, and enforces LIMIT <= max_rows.
"""

from dataclasses import dataclass

import sqlglot
from sqlglot import expressions as exp
from sqlglot.errors import SqlglotError

from erp_ask.domain.errors import UnsafeSqlError

MAX_SQL_CHARS = 20_000

ALLOWED_ROOTS: tuple[type[exp.Expr], ...] = (exp.Select, exp.SetOperation)

FORBIDDEN_NODES: tuple[type[exp.Expr], ...] = (
    exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter,
    exp.TruncateTable, exp.Copy, exp.Grant, exp.Revoke, exp.Command, exp.Set, exp.Transaction,
    exp.Commit, exp.Rollback, exp.Into, exp.Lock, exp.Use, exp.Pragma, exp.LoadData, exp.Analyze,
)  # fmt: skip

DENIED_FUNCTIONS = frozenset(
    {
        "set_config", "current_setting", "nextval", "setval", "currval", "lastval",
        "query_to_xml", "query_to_xml_and_xmlschema", "query_to_xmlschema", "cursor_to_xml",
        "table_to_xml", "schema_to_xml", "database_to_xml", "database_to_xml_and_xmlschema",
        "txid_current", "version", "current_version", "inet_server_addr", "inet_client_addr",
        "current_user", "session_user", "user", "current_database", "current_schema",
        "current_schemas",
    }
)  # fmt: skip
DENIED_PREFIXES = ("pg_", "lo_", "dblink", "file_", "binary_upgrade")
DENIED_SCHEMAS = frozenset({"pg_catalog", "information_schema", "pg_toast"})


@dataclass(frozen=True)
class SqlPolicy:
    max_rows: int
    allowed_schemas: frozenset[str] = frozenset({"public"})
    dialect: str = "postgres"
    allowed_tables: frozenset[str] | None = None  # None = any table; else only these (eval)


@dataclass(frozen=True)
class ValidatedSql:
    sql: str  # normalised, with the LIMIT enforced; this is what runs
    tables: tuple[str, ...]  # real tables referenced (CTE names excluded)
    limit: int  # rows the caller may show
    capped: bool  # True when we imposed max_rows: the SQL fetches limit + 1 to detect truncation


def validate(sql: str, policy: SqlPolicy) -> ValidatedSql:
    """Return the approved, LIMIT-capped query, or raise UnsafeSqlError with a reason."""
    root = _parse_single(sql, policy.dialect)
    if not isinstance(root, ALLOWED_ROOTS):
        raise UnsafeSqlError(f"Only SELECT queries are allowed, got {root.key.upper()}")
    for node in root.walk():
        _check_node(node)
    tables = _check_tables(root, policy.allowed_schemas)
    if policy.allowed_tables is not None:
        outside = [t for t in tables if t not in policy.allowed_tables]
        if outside:
            cased = {t.lower(): t for t in policy.allowed_tables}
            hint = 'write it "{}", in quotes'
            named = [f"{t} ({hint.format(cased[t])})" if t in cased else t for t in outside]
            raise UnsafeSqlError(f"Tables not in the given schema: {', '.join(named)}")
    limit, capped = _enforce_limit(root, policy.max_rows)
    sql_text = root.sql(dialect=policy.dialect)
    return ValidatedSql(sql=sql_text, tables=tables, limit=limit, capped=capped)


def _parse_single(sql: str, dialect: str) -> exp.Expr:
    text = sql.strip()
    if not text:
        raise UnsafeSqlError("Empty SQL")
    if len(text) > MAX_SQL_CHARS:
        raise UnsafeSqlError("SQL is too long")
    try:
        statements = [s for s in sqlglot.parse(text, read=dialect) if s is not None]
    except SqlglotError as exc:
        raise UnsafeSqlError(f"Could not parse SQL: {str(exc)[:200]}") from exc
    if len(statements) != 1:
        raise UnsafeSqlError(f"Exactly one statement allowed, got {len(statements)}")
    return statements[0]


def _check_node(node: exp.Expr) -> None:
    if isinstance(node, FORBIDDEN_NODES):
        raise UnsafeSqlError(f"Statement or clause not allowed: {node.key.upper()}")
    if isinstance(node, exp.Func):
        name = _function_name(node)
        if name in DENIED_FUNCTIONS or name.startswith(DENIED_PREFIXES):
            raise UnsafeSqlError(f"Function not allowed: {name}")


def _function_name(node: exp.Func) -> str:
    if isinstance(node, exp.Anonymous):
        return str(node.name).lower()
    return node.sql_name().lower()


def _check_tables(root: exp.Expr, allowed: frozenset[str]) -> tuple[str, ...]:
    cte_names = {cte.alias_or_name.lower() for cte in root.find_all(exp.CTE)}
    tables: list[str] = []
    for table in root.find_all(exp.Table):
        # Postgres: a quoted name keeps its case ("DataFlow"), an unquoted one folds to lower case
        quoted = isinstance(table.this, exp.Identifier) and table.this.quoted
        name = table.name if quoted else table.name.lower()
        schema = table.db.lower()
        if not name:  # table-valued function, e.g. FROM generate_series(...)
            continue
        if table.catalog:
            raise UnsafeSqlError("Cross-database references are not allowed")
        if schema in DENIED_SCHEMAS or name.lower().startswith("pg_"):
            raise UnsafeSqlError(f"System catalog access is not allowed: {table.sql()}")
        if schema and schema not in allowed:
            raise UnsafeSqlError(f"Schema not allowed: {schema}")
        if not schema and name.lower() in cte_names:
            continue
        if name not in tables:
            tables.append(name)
    return tuple(tables)


def _enforce_limit(root: exp.Expr, max_rows: int) -> tuple[int, bool]:
    """Keep a user LIMIT / FETCH <= max_rows; else LIMIT max_rows + 1 (probes for truncation)."""
    requested: int | None = None
    for key in ("limit", "fetch"):
        clause = root.args.get(key)
        if clause is None:
            continue
        value = clause.args.get("expression") or clause.args.get("count")
        if not isinstance(value, exp.Literal) or value.is_string:
            raise UnsafeSqlError("LIMIT must be a number")
        number = int(value.this)
        requested = number if requested is None else min(requested, number)
        root.set(key, None)
    capped = requested is None or requested > max_rows
    limit = max_rows if capped else int(requested or 0)
    root.set("limit", exp.Limit(expression=exp.Literal.number(limit + 1 if capped else limit)))
    return limit, capped
