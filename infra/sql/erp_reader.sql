-- Read-only role for the ERP database. Idempotent: safe to run on every start.
-- psql variables: :reader_user, :reader_pw, :admin_user, :db
-- Run as the Odoo DB superuser AFTER Odoo modules are installed.

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'reader_user', :'reader_pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'reader_user') \gexec

-- Keep the password in sync with .env
SELECT format('ALTER ROLE %I PASSWORD %L', :'reader_user', :'reader_pw') \gexec

-- Nothing but connect + read
GRANT CONNECT ON DATABASE :"db" TO :"reader_user";
GRANT USAGE ON SCHEMA public TO :"reader_user";
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM :"reader_user";
GRANT SELECT ON ALL TABLES IN SCHEMA public TO :"reader_user";

-- Tables Odoo creates later (new modules) are readable too
ALTER DEFAULT PRIVILEGES FOR ROLE :"admin_user" IN SCHEMA public
  GRANT SELECT ON TABLES TO :"reader_user";

-- Secrets are never readable, whatever SQL a model writes (docs/09-security.md).
-- 1) Tables that only hold credentials or system config: no access at all.
SELECT format('REVOKE ALL ON TABLE %I FROM %I', c.relname, :'reader_user')
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname IN (
  'ir_config_parameter', 'res_users_apikeys', 'auth_totp_device', 'auth_totp_wizard',
  'fetchmail_server', 'ir_mail_server', 'iap_account', 'res_config_settings',
  'change_password_own', 'change_password_user', 'change_password_wizard'
) \gexec

-- 2) Other tables with a secret column: column-level grants for everything else.
CREATE TEMP TABLE secret_cols AS
SELECT table_name, column_name FROM information_schema.columns
WHERE table_schema = 'public'
  AND column_name ~* '^(password|new_password|totp_secret|smtp_pass|signup_token)$|(access_token|refresh_token|private_key|client_secret|api_key|account_token)$'
  AND table_name NOT IN (SELECT relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                         WHERE n.nspname = 'public' AND NOT has_table_privilege(:'reader_user', c.oid, 'SELECT')
                           AND NOT EXISTS (SELECT 1 FROM information_schema.column_privileges p
                                           WHERE p.table_name = c.relname AND p.grantee = :'reader_user'));

SELECT format('REVOKE SELECT ON TABLE %I FROM %I', t, :'reader_user')
FROM (SELECT DISTINCT table_name t FROM secret_cols) x \gexec

SELECT format('GRANT SELECT (%s) ON TABLE %I TO %I',
              string_agg(quote_ident(c.column_name), ', ' ORDER BY c.ordinal_position), c.table_name, :'reader_user')
FROM information_schema.columns c
WHERE c.table_schema = 'public'
  AND c.table_name IN (SELECT table_name FROM secret_cols)
  AND (c.table_name, c.column_name) NOT IN (SELECT table_name, column_name FROM secret_cols)
GROUP BY c.table_name \gexec

-- Second layer: every transaction is read-only and time-boxed
ALTER ROLE :"reader_user" SET default_transaction_read_only = on;
ALTER ROLE :"reader_user" SET statement_timeout = '10s';
ALTER ROLE :"reader_user" SET idle_in_transaction_session_timeout = '30s';
ALTER ROLE :"reader_user" CONNECTION LIMIT 60;
-- One bad join must not fill the disk. Only a real superuser may set this (not the RDS admin).
SELECT format('ALTER ROLE %I SET temp_file_limit = %L', :'reader_user', '2GB')
WHERE (SELECT rolsuper FROM pg_roles WHERE rolname = current_user) \gexec
