#!/usr/bin/env bash
# Loads the 18 LiveSQLBench-large databases that have tasks into the odoo-db server, as
# lsb_<db_id> (e.g. lsb_solar_panel_large), readable by erp_reader only.
# Per-table dumps are loaded in the official order; foreign keys whose target table came later are
# re-applied in a second pass. Usage: eval/livesqlbench/load_dbs.sh [db_id ...]  (repo root, `make up`)
set -euo pipefail
ROOT=eval/data/external/livesqlbench-large
DUMPS=$ROOT/dumps/postgre_table_dumps_large
TASKS=$ROOT/hf/livesqlbench_large_v1_data.jsonl
LOG=$ROOT/load.log
READER=$(sed -n 's/^ERP_DB_READONLY_USER=//p' .env); READER=${READER:-erp_reader}
PGQ() { docker compose exec -T odoo-db sh -c "$1" </dev/null; }
PSQL() { docker compose exec -T odoo-db sh -c "psql -q -U \"\$POSTGRES_USER\" -d $1 -v ON_ERROR_STOP=0"; }

DBS=("$@")
[ ${#DBS[@]} -gt 0 ] || DBS=($(python3 -I -c 'import json,sys
print("\n".join(sorted({json.loads(l)["selected_database"] for l in open(sys.argv[1]) if l.strip()})))' "$TASKS"))
: > "$LOG"
for db in "${DBS[@]}"; do
  PGQ "dropdb -U \"\$POSTGRES_USER\" --if-exists --force lsb_$db && createdb -U \"\$POSTGRES_USER\" -E UTF8 -T template0 lsb_$db"
  python3 -I eval/livesqlbench/table_order.py files "$DUMPS" "$db" | while read -r f; do cat "$f"; done \
    | PSQL "lsb_$db" >/dev/null 2>>"$LOG"
  python3 -I eval/livesqlbench/table_order.py fks "$DUMPS" "$db" | PSQL "lsb_$db" >/dev/null 2>/dev/null || true
  PGQ "psql -q -U \"\$POSTGRES_USER\" -d lsb_$db -c 'REVOKE ALL ON SCHEMA public FROM PUBLIC; GRANT CONNECT ON DATABASE lsb_$db TO $READER; GRANT USAGE ON SCHEMA public TO $READER; GRANT SELECT ON ALL TABLES IN SCHEMA public TO $READER; ANALYZE;'"
  n=$(PGQ "psql -tA -U \"\$POSTGRES_USER\" -d lsb_$db -c \"SELECT (SELECT count(*) FROM pg_tables WHERE schemaname='public') || ' tables, ' || (SELECT count(*) FROM pg_constraint WHERE contype='f') || ' FKs'\"")
  echo "lsb_$db: $n (files: $(python3 -I eval/livesqlbench/table_order.py files "$DUMPS" "$db" | wc -l | tr -d ' '), FK statements: $(python3 -I eval/livesqlbench/table_order.py fks "$DUMPS" "$db" | grep -c 'FOREIGN KEY'))"
done
echo "load errors (first pass, FK ordering errors expected): $(grep -c ERROR "$LOG" || true) — see $LOG"
