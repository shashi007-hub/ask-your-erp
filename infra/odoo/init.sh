#!/bin/sh
# One-shot: install Odoo modules with demo data (only if not yet installed),
# then create/refresh the read-only role. Runs in the odoo image.
set -eu

DB="${ERP_DB_NAME:-odoo}"
MODULES="purchase,stock,sale_management,account"
export PGHOST="${ERP_DB_HOST:-odoo-db}" PGUSER="$ERP_DB_ADMIN_USER" PGPASSWORD="$ERP_DB_ADMIN_PASSWORD"

installed=$(psql -d "$DB" -tAc \
  "SELECT count(*) FROM ir_module_module
   WHERE name IN ('purchase','stock','sale_management','account') AND state = 'installed'" \
  2>/dev/null || echo 0)

if [ "$installed" = "4" ]; then
  echo "odoo-init: modules already installed, skipping"
else
  echo "odoo-init: installing $MODULES with demo data (takes a few minutes)"
  odoo --db_host="$PGHOST" --db_user="$ERP_DB_ADMIN_USER" --db_password="$ERP_DB_ADMIN_PASSWORD" \
    -d "$DB" -i "$MODULES" --with-demo --stop-after-init --no-http
fi

echo "odoo-init: applying read-only role"
psql -d "$DB" -v ON_ERROR_STOP=1 -q \
  -v db="$DB" \
  -v reader_user="$ERP_DB_READONLY_USER" \
  -v reader_pw="$ERP_DB_READONLY_PASSWORD" \
  -v admin_user="$ERP_DB_ADMIN_USER" \
  -f /init/erp_reader.sql
echo "odoo-init: done"
