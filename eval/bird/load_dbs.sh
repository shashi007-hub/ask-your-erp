#!/usr/bin/env bash
# Loads BIRD Mini-Dev (PostgreSQL dump: all 11 databases in one schema) into the odoo-db server:
#   bird_all            the dump as shipped (used to run the gold SQL check)
#   bird_<db_id> (x11)  one database per BIRD database, only its own tables, read by erp_reader
# Usage: eval/bird/load_dbs.sh   (from the repo root; needs `make up`)
set -euo pipefail
ROOT=eval/data/external/bird-minidev/unpacked/minidev
DUMP=$ROOT/MINIDEV_postgresql/BIRD_dev.sql
TABLES=$ROOT/MINIDEV/dev_tables.json
PG="docker compose exec -T odoo-db sh -c"
PGQ() { docker compose exec -T odoo-db sh -c "$1" </dev/null; }
READER=$(sed -n 's/^ERP_DB_READONLY_USER=//p' .env); READER=${READER:-erp_reader}

[ "${SKIP_ALL:-}" ] || $PG 'dropdb -U "$POSTGRES_USER" --if-exists --force bird_all && createdb -U "$POSTGRES_USER" bird_all'
[ "${SKIP_ALL:-}" ] || $PG 'psql -q -U "$POSTGRES_USER" -d bird_all -v ON_ERROR_STOP=0' < <(grep -v 'OWNER TO' "$DUMP") >/dev/null

python3 -I -c 'import json,sys
for d in json.load(open(sys.argv[1])): print(d["db_id"], " ".join(d["table_names_original"]))' "$TABLES" |
while read -r db tables; do
  args=""; for t in $tables; do args="$args -t public.\"$(echo "$t" | tr 'A-Z' 'a-z')\""; done
  PGQ "dropdb -U \"\$POSTGRES_USER\" --if-exists --force bird_$db && createdb -U \"\$POSTGRES_USER\" bird_$db"
  PGQ "pg_dump -U \"\$POSTGRES_USER\" --no-owner $args bird_all | psql -q -U \"\$POSTGRES_USER\" -d bird_$db" >/dev/null
  PGQ "psql -q -U \"\$POSTGRES_USER\" -d bird_$db -c 'GRANT CONNECT ON DATABASE bird_$db TO $READER; GRANT USAGE ON SCHEMA public TO $READER; REVOKE CREATE ON SCHEMA public FROM PUBLIC; GRANT SELECT ON ALL TABLES IN SCHEMA public TO $READER; ANALYZE;'"
  n=$(PGQ "psql -tA -U \"\$POSTGRES_USER\" -d bird_$db -c \"SELECT count(*) FROM pg_tables WHERE schemaname='public'\"")
  echo "bird_$db: $n tables (expected $(echo $tables | wc -w | tr -d ' '))"
done
