# P0 — Foundation (weeks 1–2)

**Goal:** everything starts with one command, the demo user can log in to a modern Angular shell, and any LLM
call is priced and visible on a basic spend page. No question answering yet.

## Inputs
- This kit (docs, `config/`, `.env.example`)
- Docker; Odoo Community image (latest stable, pinned by tag) with demo data
- Sarvam API key (`SARVAM_API_KEY`)

## Steps
1. **Repo skeleton**: `backend/`, `frontend/`, `infra/`, `config/`, `eval/`, `Makefile`, root `docker-compose.yml`, CI workflow (lint + tests).
2. **Odoo with demo data**: compose services `odoo` + `odoo-db`; init script installs Purchase, Inventory, Sales, Invoicing with demo data; `infra/sql/erp_reader.sql` creates the read-only role; `make erp-snapshot` dumps the DB for fast resets.
3. **App DB**: Postgres + pgvector; Alembic migration for `users`, `sessions`, `llm_calls`, `budget_settings`.
4. **Backend core**: `settings.py`, `container.py`, `main.py`, structured logging, `api/errors.py`, `/api/health`.
5. **Auth**: `auth/passwords.py` (Argon2), `auth/tokens.py` (signed session id), `auth/csrf.py`, `auth/service.py`; routers `/auth/login|logout|me`; demo user seeded from env at startup; login rate limit.
6. **LLM layer**: `ChatRequest/ChatResponse`, `llm/sarvam.py` (httpx, OpenAI-compatible), `llm/stub.py`, `llm/pricing.py`, `llm/tokens.py`, `llm/metered.py`, budget guard.
7. **Spike: Sarvam usage field** — call each configured model once with a tiny prompt; record whether `usage` is returned; document the result in `docs/06-models-and-costs.md`.
8. **Usage API**: `/usage/summary`, `/usage/daily`, `/usage/by-model`, `/usage/by-step`, `/usage/calls`, `/usage/budget`.
9. **Frontend shell**: Angular app, Tailwind v4, design tokens, light/dark theme, our `ui/` primitives (button, input, card, badge, kbd, skeleton, toast, data-table, meter, bar-chart), app-shell with sidebar + top bar + spend pill, login page, auth store/guard/interceptors, API client generated from `openapi.yaml`.
10. **Spend page v1**: KPI tiles, budget meter, recent calls table (daily/by-model charts can be basic).

## Outputs
- `make up` → Odoo (demo data), both DBs, backend `:8000`, frontend `:4200`
- Working login/logout with the demo user; protected routes
- `llm_calls` populated by the spike; spend pill and spend page show real ₹
- CI green

## Definition of done
- [ ] Fresh clone → `cp .env.example .env` → `make up` works with no manual steps besides keys
- [ ] `erp_reader` cannot INSERT/UPDATE/DELETE/CREATE (test proves it)
- [ ] Auth tests: login ok/fail, rate limit, CSRF required, 401 on protected routes
- [ ] Every LLM call in the spike appears in `llm_calls` with cost; estimated flag correct
- [ ] No file > 250 lines; ruff + mypy strict + frontend lint clean
- [ ] Phase report written
