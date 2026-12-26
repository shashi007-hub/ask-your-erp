# 05 — API specification

Base path `/api`. JSON in and out. Auth by HttpOnly session cookie `session`; CSRF by double-submit:
the backend sets a readable `csrf_token` cookie, the frontend sends it back in `X-CSRF-Token` on every
POST/PUT/DELETE. Machine-readable contract: `docs/openapi.yaml` (source of truth for the Angular client).

## Errors (all endpoints)

```json
{ "error": { "code": "unsafe_sql", "message": "Only a single SELECT is allowed.", "request_id": "…" } }
```

| HTTP | code | When |
| --- | --- | --- |
| 400 | `validation_error` | Bad request body |
| 401 | `unauthenticated` | No/expired session |
| 403 | `csrf_failed` | Missing or wrong CSRF token |
| 404 | `not_found` | Unknown id |
| 409 | `index_not_ready` | Questions asked before the schema index exists |
| 422 | `unsafe_sql` | Validator rejected generated SQL after all retries |
| 429 | `rate_limited` | Login attempts or question rate exceeded |
| 402 | `budget_exceeded` | Monthly LLM budget reached and hard stop is on |
| 502 | `llm_unavailable` | Model provider error after retries |
| 504 | `query_timeout` | ERP query exceeded statement timeout |

## Auth

| Method | Path | Body | Response |
| --- | --- | --- | --- |
| POST | `/auth/login` | `{username, password}` | 200 `{user}` + sets `session`, `csrf_token` cookies |
| POST | `/auth/guest` | — | 200 `{user}` + the same cookies; how visitors get in without a login |
| POST | `/auth/logout` | — | 204, revokes session |
| GET | `/auth/me` | — | 200 `{user}` or 401 |

Login is rate-limited (5 / minute / IP). Wrong username and wrong password return the same message.

## Questions

| Method | Path | Body / query | Response |
| --- | --- | --- | --- |
| POST | `/questions` | `{question: string(3..500), config?: "default" \| ablation name}` | 202 `{question_id}` |
| GET | `/questions/{id}/events` | — | `text/event-stream` (see below) |
| GET | `/questions/{id}` | — | 200 `QuestionDetail` |
| GET | `/questions` | `limit≤50, cursor, q` | 200 `{items: QuestionSummary[], next_cursor}` |
| POST | `/questions/{id}/rerun` | — | 202 `{question_id}` (new id) |
| POST | `/questions/{id}/feedback` | `{rating: -1 \| 1, comment?}` | 204 |
| GET | `/questions/{id}/result.csv` | — | `text/csv` |

### SSE events on `/questions/{id}/events`

Each event: `event: <type>` and `data: <json>`. Late subscribers receive stored events first (replay from
`question_events`), then live ones.

| type | data | Notes |
| --- | --- | --- |
| `stage` | `{stage: "retrieving" \| "reranking" \| "joining" \| "rules" \| "generating" \| "validating" \| "executing" \| "summarizing", attempt: int}` | Drives progress chips |
| `retrieval` | `{tables: [{name, score, reason: "retrieved" \| "bridge"}], rules: [{key, text}], examples: int}` | For tables-used + why-tables drawer |
| `sql` | `{sql, attempt}` | Each attempt, including failed ones |
| `retry` | `{attempt, reason}` | Validation/execution/sanity failure that triggered a retry |
| `result` | `{columns: [{name, type}], rows: any[][], row_count, truncated}` | Max 1,000 rows |
| `answer` | `{summary, assumptions: string[], cost_inr, tokens: {prompt, completion}, latency_ms}` | Final |
| `error` | `{code, message, stage}` | Terminal |
| `done` | `{status: "answered" \| "refused" \| "failed"}` | Always last |

## Schema explorer

| Method | Path | Query | Response |
| --- | --- | --- | --- |
| GET | `/schema/tables` | `q, module, limit, cursor` | `{items: [{name, description, column_count, row_count_estimate}], next_cursor}` |
| GET | `/schema/tables/{name}` | — | `{name, description, columns: [{name, type, description, references?}], related: [{table, via}]}` |
| GET | `/schema/status` | — | `{indexed: bool, schema_hash, card_count, built_at}` |

## Admin (the owner; the demo user locally)

| Method | Path | Body | Response |
| --- | --- | --- | --- |
| POST | `/admin/index/rebuild` | `{describe_missing: bool}` | 202 `{job_id}` |
| GET | `/admin/jobs/{id}` | — | `{status, progress, cost_inr, error?}` |

## Usage / LLM expense tracker

All amounts in INR (Sarvam prices are in ₹). Dates in ISO 8601.

| Method | Path | Query | Response |
| --- | --- | --- | --- |
| GET | `/usage/summary` | `from, to` | `{total_inr, calls, prompt_tokens, completion_tokens, estimated_share, avg_per_question_inr, budget: {monthly_inr, used_inr, used_pct, hard_stop}}` |
| GET | `/usage/daily` | `from, to` | `{days: [{date, total_inr, calls}]}` |
| GET | `/usage/by-model` | `from, to` | `{items: [{model, calls, prompt_tokens, completion_tokens, total_inr}]}` |
| GET | `/usage/by-step` | `from, to` | `{items: [{step, calls, total_inr, avg_latency_ms}]}` |
| GET | `/usage/calls` | `limit≤100, cursor, model?, step?` | `{items: LlmCall[], next_cursor}` |
| GET | `/usage/budget` | — | `{monthly_inr, hard_stop}` |
| PUT | `/usage/budget` | `{monthly_inr, hard_stop}` | 200 same |

## Health

`GET /api/health` → `{status: "ok", erp_db: bool, app_db: bool, index: bool, llm: "sarvam" | "stub"}` (no auth).
