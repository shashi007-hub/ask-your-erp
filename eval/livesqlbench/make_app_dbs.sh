#!/usr/bin/env bash
# One app database per LiveSQLBench-large database (lsb_app_<db_id>): its own schema cards and
# llm_calls, so the Odoo index in `app` is never touched. Usage: eval/livesqlbench/make_app_dbs.sh
set -euo pipefail
PW=$(sed -n 's/^APP_DB_PASSWORD=//p' .env)
for db in $(docker compose exec -T odoo-db sh -c 'psql -tA -U "$POSTGRES_USER" -d postgres -c "SELECT substr(datname, 5) FROM pg_database WHERE datname LIKE '"'"'lsb\_%'"'"'"' </dev/null); do
  docker compose exec -T app-db sh -c "psql -tA -U app -d app -c \"SELECT 1 FROM pg_database WHERE datname='lsb_app_$db'\" | grep -q 1 || createdb -U app lsb_app_$db" </dev/null
  (cd backend && APP_DATABASE_URL="postgresql+psycopg://app:$PW@localhost:5434/lsb_app_$db" uv run alembic upgrade head >/dev/null 2>&1) && echo "lsb_app_$db migrated"
done
