# 09 — Security

| Threat | Control (layer 1) | Control (layer 2) |
| --- | --- | --- |
| Model writes destructive SQL | sqlglot allow-list validator | DB role `erp_reader` has SELECT only; transaction set READ ONLY |
| Prompt injection via question, DB values or glossary text | Validator decides, not the model; values, rules and examples are framed as reference data in the prompt (`llm/prompts/sql_context_*.md`) | Read-only role; no tools beyond SELECT |
| Expensive queries (DoS) | `statement_timeout`, row limit, result size cap (`sql/result_size.py`), no functions that build huge values | Per-user and per-IP question limits, max questions at once, `temp_file_limit` on the role |
| A function that hides a query or reaches the server (`ts_stat`, `pg_*`) | Functions sqlglot does not know must be on an allow-list (`sql/functions.py`) | Read-only role |
| A visitor using admin powers | `is_admin` needed for index rebuilds, the budget and choosing a pipeline | Guests are never admin; a demo account cannot be admin in production |
| Anonymous visitors (no login) | Each gets a private, non-admin guest account (`auth/guests.py`), so history stays private and CSRF still applies | New guests limited per IP; questions limited per IP across guests; deleted after ~7 days |
| Huge request bodies | 64 KB cap before login and parsing (`api/body_limit.py`) | `--limit-concurrency` on uvicorn |
| Development settings on a public server | `production_checks.py`: the image refuses to start with placeholder passwords, insecure cookies, an admin demo user or no daily budget | Dev ports bound to 127.0.0.1; `docker-compose.prod.yml` publishes only the web container, on 127.0.0.1, and keeps the databases on a network without internet |
| Someone else on the same server | Own Linux user without sudo or Docker (`infra/server/add-user.sh`); `.env.prod` readable by `deploy` only; Caddy's admin port replaced by a private socket | They can reach `127.0.0.1:8100` directly and dodge the per-IP limits; the daily budget still applies |
| Data exfiltration to model provider | Only schema cards + ≤ 50 result rows sent to summariser; no free-text/personal columns in samples | Config allow-list of columns permitted in prompts |
| ERP secrets reach a prompt or an answer (password hashes, tokens, API keys, `database.secret`) | `erp_reader` has no access to credential/config tables and column-level grants that omit secret columns (`infra/sql/erp_reader.sql`, re-applied on every start) | Integration tests prove `SELECT password`, `SELECT *` on `res_users` and `ir_config_parameter` are refused |
| Credential stuffing | Rate-limited login (`LOGIN_ATTEMPTS_PER_MINUTE`, default 5 per IP, /64 for IPv6; `FORWARDED_ALLOW_IPS` must name the reverse proxy; only the stub e2e run raises it), generic errors, Argon2 hashes | Session revocation on logout, TTL |
| CSRF | Double-submit token on all mutating requests, SameSite=Lax cookies | CORS locked to frontend origin |
| XSS | Angular escaping; SQL and answers rendered as text; no `innerHTML` with model output | CSP on the SPA (`script-src 'self'`, `frame-ancestors 'none'`, set in `frontend/Caddyfile` and, for development, `angular.json`) and `default-src 'none'` on every `/api/` response (`api/security_headers.py`), plus nosniff, DENY framing, no-referrer |
| Secrets leakage | `.env` only, never committed; never logged | Separate DB roles per purpose |
| Runaway spend | Monthly budget with hard stop, plus a daily cap (`DAILY_BUDGET_INR`) | Spend pill + daily view |

Create the read-only role in the Odoo DB (run once by an admin, documented in `infra/sql/erp_reader.sql`):

```sql
CREATE ROLE erp_reader LOGIN PASSWORD '…';
GRANT CONNECT ON DATABASE odoo TO erp_reader;
GRANT USAGE ON SCHEMA public TO erp_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO erp_reader;
ALTER ROLE erp_reader SET default_transaction_read_only = on;
ALTER ROLE erp_reader SET statement_timeout = '10s';
```
