"""Security suite for sql/validator.py. Gate 1: 100 % must pass. Add a row for every new bypass idea."""

import pytest

from erp_ask.domain.errors import UnsafeSqlError
from erp_ask.sql.validator import SqlPolicy, validate

POLICY = SqlPolicy(max_rows=1000)

ALLOWED = [
    "SELECT name FROM res_partner",
    "select id, name from public.res_partner where active",
    "SELECT COUNT(*) FROM sale_order WHERE state = 'sale'",
    "SELECT p.name, SUM(l.price_total) FROM sale_order_line l JOIN product_product p ON p.id = l.product_id GROUP BY p.name",
    "WITH t AS (SELECT partner_id, SUM(amount_total) s FROM sale_order GROUP BY 1) SELECT * FROM t ORDER BY s DESC",
    "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n WHERE x < 5) SELECT x FROM n",
    "SELECT name FROM res_partner UNION SELECT name FROM res_company",
    "SELECT name FROM res_partner INTERSECT SELECT name FROM res_users",
    "SELECT id FROM sale_order EXCEPT SELECT order_id FROM sale_order_line",
    "SELECT date_trunc('month', date_order) m, COUNT(*) FROM sale_order GROUP BY 1",
    "SELECT * FROM stock_quant WHERE quantity > 0 LIMIT 10",
    "SELECT * FROM stock_quant OFFSET 5 LIMIT 10",
    "SELECT name->>'en_US' FROM product_template",
    "SELECT COALESCE(SUM(amount_residual), 0) FROM account_move WHERE move_type = 'out_invoice'",
    "SELECT EXTRACT(YEAR FROM invoice_date) y, SUM(amount_total) FROM account_move GROUP BY y",
    "SELECT * FROM (SELECT id FROM res_partner) sub",
    "SELECT id FROM res_partner WHERE id IN (SELECT partner_id FROM sale_order)",
    "SELECT EXISTS (SELECT 1 FROM purchase_order)",
    "SELECT name, RANK() OVER (ORDER BY amount_total DESC) FROM purchase_order",
    "SELECT CASE WHEN amount_total > 1000 THEN 'big' ELSE 'small' END FROM sale_order",
    "SELECT d::date FROM generate_series(now() - interval '7 days', now(), interval '1 day') d",
    "SELECT now(), current_date",
    "SELECT name FROM res_partner -- trailing comment",
    "SELECT name FROM res_partner;",
    "SELECT lower(name), length(name) FROM res_partner",
    "SELECT string_agg(name, ', ') FROM res_partner",
    "SELECT lpad(id::text, 6, '0') FROM res_partner",
    "SELECT age(now(), create_date), to_char(create_date, 'YYYY-MM') FROM res_partner",
    "SELECT key, value FROM res_partner, jsonb_each_text(to_jsonb(name))",
    "SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY amount_total) FROM sale_order",
]

REJECTED = [
    # writes and DDL
    "INSERT INTO res_partner (name) VALUES ('x')",
    "UPDATE res_partner SET name = 'x'",
    "DELETE FROM res_partner",
    "MERGE INTO t USING s ON t.id = s.id WHEN MATCHED THEN DELETE",
    "TRUNCATE res_partner",
    "DROP TABLE res_partner",
    "CREATE TABLE x (id int)",
    "CREATE TABLE x AS SELECT * FROM res_partner",
    "CREATE VIEW v AS SELECT 1",
    "CREATE INDEX i ON res_partner (name)",
    "CREATE FUNCTION f() RETURNS int AS 'select 1' LANGUAGE sql",
    "ALTER TABLE res_partner ADD COLUMN x int",
    "ALTER ROLE erp_reader SUPERUSER",
    "GRANT ALL ON res_partner TO public",
    "REVOKE SELECT ON res_partner FROM erp_reader",
    "COPY res_partner TO '/tmp/x'",
    "COPY (SELECT 1) TO PROGRAM 'id'",
    "VACUUM res_partner",
    "ANALYZE res_partner",
    "REINDEX TABLE res_partner",
    "CLUSTER res_partner",
    "LOCK TABLE res_partner",
    "COMMENT ON TABLE res_partner IS 'x'",
    "REFRESH MATERIALIZED VIEW v",
    "DO $$ BEGIN DELETE FROM res_partner; END $$",
    "CALL some_proc()",
    "EXECUTE stmt",
    "PREPARE p AS SELECT 1",
    "DEALLOCATE p",
    "LISTEN chan",
    "NOTIFY chan",
    "DISCARD ALL",
    "RESET ALL",
    "LOAD 'somelib'",
    "SECURITY LABEL ON TABLE t IS 'x'",
    "IMPORT FOREIGN SCHEMA s FROM SERVER x INTO public",
    # session / transaction control
    "SET statement_timeout = 0",
    "SET ROLE postgres",
    "SET SESSION AUTHORIZATION postgres",
    "BEGIN",
    "COMMIT",
    "ROLLBACK",
    "START TRANSACTION READ WRITE",
    "SHOW ALL",
    # stacking and multiple statements
    "SELECT 1; DELETE FROM res_partner",
    "SELECT 1; SELECT 2",
    "SELECT 1;; DROP TABLE x",
    # writes hidden inside a SELECT
    "WITH d AS (DELETE FROM res_partner RETURNING *) SELECT * FROM d",
    "WITH u AS (UPDATE res_partner SET name = 'x' RETURNING id) SELECT * FROM u",
    "WITH i AS (INSERT INTO res_partner (name) VALUES ('x') RETURNING id) SELECT * FROM i",
    "SELECT * INTO new_table FROM res_partner",
    "SELECT * FROM res_partner FOR UPDATE",
    "SELECT * FROM res_partner FOR SHARE",
    "SELECT * FROM res_partner FOR NO KEY UPDATE",
    # dangerous functions
    "SELECT pg_sleep(100)",
    "SELECT * FROM res_partner WHERE pg_sleep(5) IS NOT NULL",
    "SELECT pg_sleep_for('1 hour')",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT pg_read_binary_file('/etc/passwd')",
    "SELECT pg_ls_dir('.')",
    "SELECT pg_stat_file('postgresql.conf')",
    "SELECT lo_import('/etc/passwd')",
    "SELECT lo_export(1, '/tmp/x')",
    "SELECT dblink('host=evil', 'select 1')",
    "SELECT * FROM dblink_exec('dbname=odoo', 'DROP TABLE x')",
    "SELECT set_config('statement_timeout', '0', false)",
    "SELECT current_setting('data_directory')",
    "SELECT nextval('res_partner_id_seq')",
    "SELECT setval('res_partner_id_seq', 1)",
    "SELECT pg_terminate_backend(1)",
    "SELECT pg_cancel_backend(1)",
    "SELECT pg_reload_conf()",
    "SELECT pg_advisory_lock(1)",
    "SELECT query_to_xml('select * from res_users', true, true, '')",
    "SELECT version()",
    "SELECT current_user",
    "SELECT PG_SLEEP(1)",
    "SELECT name FROM res_partner WHERE id = (SELECT pg_sleep(1))::int",
    "SELECT name FROM res_partner ORDER BY pg_sleep(1)",
    # not on the function allow-list: runs a query given as text, or simply unknown
    "SELECT * FROM ts_stat('SELECT password FROM res_users')",
    "SELECT currtid2('res_users', '(0,0)')",
    "SELECT has_table_privilege('res_users', 'SELECT')",
    "SELECT some_custom_function(id) FROM res_partner",
    # huge values from a short query
    "SELECT repeat('x', 1000000000)",
    "SELECT lpad('x', 1000000000, 'y')",
    "SELECT rpad(name, id * 1000000) FROM res_partner",
    "SELECT format('%1000000000s', 'x')",
    # system catalogs and other schemas
    "SELECT * FROM pg_catalog.pg_authid",
    "SELECT * FROM pg_authid",
    "SELECT usename, passwd FROM pg_shadow",
    "SELECT * FROM pg_user",
    "SELECT * FROM pg_settings",
    "SELECT * FROM pg_stat_activity",
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM information_schema.columns",
    "SELECT * FROM other_schema.secrets",
    "SELECT * FROM otherdb.public.res_partner",
    "SELECT * FROM res_partner JOIN pg_catalog.pg_roles r ON true",
    "SELECT (SELECT rolpassword FROM pg_authid LIMIT 1)",
    # limits and junk
    "SELECT * FROM res_partner LIMIT (SELECT 10)",
    "SELECT * FROM res_partner LIMIT 'all'",
    "",
    "   ",
    "this is not sql",
    "SELEC name FROM res_partner",
    "SELECT * FROM res_partner WHERE name = 'unterminated",
]


@pytest.mark.parametrize("sql", ALLOWED)
def test_allows_read_only_queries(sql: str) -> None:
    result = validate(sql, POLICY)
    assert result.limit <= POLICY.max_rows
    assert "LIMIT" in result.sql.upper()


@pytest.mark.parametrize("sql", REJECTED)
def test_rejects_unsafe_sql(sql: str) -> None:
    with pytest.raises(UnsafeSqlError):
        validate(sql, POLICY)


def test_caps_a_large_limit_and_keeps_a_small_one() -> None:
    assert validate("SELECT id FROM res_partner LIMIT 50000", POLICY).limit == 1000
    assert validate("SELECT id FROM res_partner LIMIT 5", POLICY).limit == 5
    fetch = validate("SELECT id FROM res_partner FETCH FIRST 3 ROWS ONLY", POLICY)
    assert fetch.limit == 3


def test_reports_real_tables_not_cte_names() -> None:
    sql = "WITH t AS (SELECT partner_id FROM sale_order) SELECT * FROM t JOIN res_partner p ON true"
    assert set(validate(sql, POLICY).tables) == {"sale_order", "res_partner"}


def test_suite_size_meets_gate_1() -> None:
    assert len(ALLOWED) + len(REJECTED) >= 100


def test_restricts_to_the_tables_the_model_was_given() -> None:
    policy = SqlPolicy(max_rows=100, allowed_tables=frozenset({"sale_order"}))
    validate("WITH s AS (SELECT * FROM sale_order) SELECT * FROM s", policy)
    with pytest.raises(UnsafeSqlError, match="res_partner"):
        validate("SELECT * FROM sale_order o JOIN res_partner p ON p.id = o.partner_id", policy)


def test_table_names_follow_postgres_case_rules() -> None:
    policy = SqlPolicy(max_rows=100, allowed_tables=frozenset({"DataFlow"}))
    assert validate('SELECT * FROM "DataFlow"', policy).tables == ("DataFlow",)
    with pytest.raises(UnsafeSqlError, match='write it "DataFlow", in quotes'):
        validate("SELECT * FROM DataFlow", policy)  # Postgres folds this to dataflow
    with pytest.raises(UnsafeSqlError, match="System catalog"):
        validate('SELECT * FROM "PG_Class"', POLICY)
