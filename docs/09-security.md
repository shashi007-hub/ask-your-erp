# 09 — Security

| Threat | Control (layer 1) | Control (layer 2) |
| --- | --- | --- |
| Model writes destructive SQL | sqlglot allow-list validator | DB role `erp_reader` has SELECT only; transaction set READ ONLY |
| Prompt injection via question, DB values or glossary text | Validator decides, not the model; values, rules and examples are framed as reference data in the prompt (`llm/prompts/sql_context_*.md`) | Read-only role; no tools beyond SELECT |
| Expensive queries (DoS) | `statement_timeout`, row limit, EXPLAIN cost check | Per-user question rate limit |
| Data exfiltration to model provider | Only schema cards + ≤ 50 result rows sent to summariser; no free-text/personal columns in samples | Config allow-list of columns permitted in prompts |
| ERP secrets reach a prompt or an answer (password hashes, tokens, API keys, `database.secret`) | `erp_reader` has no access to credential/config tables and column-level grants that omit secret columns (`infra/sql/erp_reader.sql`, re-applied on every start) | Integration tests prove `SELECT password`, `SELECT *` on `res_users` and `ir_config_parameter` are refused |
| Credential stuffing | Rate-limited login (`LOGIN_ATTEMPTS_PER_MINUTE`, default 5 per IP; only the stub e2e run raises it), generic errors, Argon2 hashes | Session revocation on logout, TTL |
| CSRF | Double-submit token on all mutating requests, SameSite=Lax cookies | CORS locked to frontend origin |
| XSS | Angular escaping; SQL and answers rendered as text; no `innerHTML` with model output | CSP on the SPA (`script-src 'self'`, `frame-ancestors 'none'`, set in `angular.json` serve headers) and `default-src 'none'` on every `/api/` response (`api/security_headers.py`), plus nosniff, DENY framing, no-referrer |
| Secrets leakage | `.env` only, never committed; never logged | Separate DB roles per purpose |
| Runaway spend | Budget guard with hard stop | Spend pill + daily view |

Create the read-only role in the Odoo DB (run once by an admin, documented in `infra/sql/erp_reader.sql`):

```sql
CREATE ROLE erp_reader LOGIN PASSWORD '…';
GRANT CONNECT ON DATABASE odoo TO erp_reader;
GRANT USAGE ON SCHEMA public TO erp_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO erp_reader;
ALTER ROLE erp_reader SET default_transaction_read_only = on;
ALTER ROLE erp_reader SET statement_timeout = '10s';
```
