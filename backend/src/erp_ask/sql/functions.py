"""Which SQL functions generated queries may call (used by sql/validator.py).

Functions sqlglot knows (SUM, DATE_TRUNC, ...) are standard SQL and allowed unless denied below.
Any other function must be on EXTRA_ALLOWED: a name nobody thought of, such as ts_stat() (which
runs a query given as text), is refused by default. The list covers what the eval queries use.
"""

from sqlglot import expressions as exp

from erp_ask.domain.errors import UnsafeSqlError

EXTRA_ALLOWED = frozenset(
    {
        "age", "clock_timestamp", "div", "isfinite", "make_interval", "num_nonnulls", "num_nulls",
        "regexp_count", "regexp_match", "regexp_matches", "regexp_split_to_array",
        "regexp_split_to_table", "regexp_substr", "unaccent", "cardinality", "array_position",
        "json_agg", "json_array_elements", "json_array_elements_text", "json_array_length",
        "json_build_array", "json_build_object", "json_each", "json_each_text", "json_object_keys",
        "json_typeof", "jsonb_agg", "jsonb_array_elements", "jsonb_array_elements_text",
        "jsonb_array_length", "jsonb_build_array", "jsonb_build_object", "jsonb_each",
        "jsonb_each_text", "jsonb_extract_path", "jsonb_extract_path_text", "jsonb_object_agg",
        "jsonb_object_keys", "jsonb_set", "jsonb_strip_nulls", "jsonb_typeof",
        "row_to_json", "to_json", "to_jsonb",
    }
)  # fmt: skip
DENIED = frozenset(
    {
        "set_config", "current_setting", "nextval", "setval", "currval", "lastval",
        "query_to_xml", "query_to_xml_and_xmlschema", "query_to_xmlschema", "cursor_to_xml",
        "table_to_xml", "schema_to_xml", "database_to_xml", "database_to_xml_and_xmlschema",
        "txid_current", "version", "current_version", "inet_server_addr", "inet_client_addr",
        "current_user", "session_user", "user", "current_database", "current_schema",
        "current_schemas", "current_catalog",
        # A short call that builds a value of up to 1 GB, which the backend must then hold.
        "repeat", "space", "format",
    }
)  # fmt: skip
DENIED_PREFIXES = ("pg_", "lo_", "dblink", "file_", "binary_upgrade")
MAX_PAD = 1_000


def check_function(node: exp.Func) -> None:
    known = not isinstance(node, exp.Anonymous)
    name = (node.sql_name() if known else str(node.name)).lower()
    if name in DENIED or name.startswith(DENIED_PREFIXES):
        raise UnsafeSqlError(f"Function not allowed: {name}")
    if not known and name not in EXTRA_ALLOWED:
        raise UnsafeSqlError(f"Function not allowed: {name}")
    if isinstance(node, exp.Pad):
        _check_pad(node)


def _check_pad(node: exp.Pad) -> None:
    length = node.expression
    small = isinstance(length, exp.Literal) and length.is_int and int(length.this) <= MAX_PAD
    if not small:
        raise UnsafeSqlError(f"LPAD/RPAD length must be a number up to {MAX_PAD}")
