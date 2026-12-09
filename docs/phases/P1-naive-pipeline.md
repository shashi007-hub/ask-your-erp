# P1 — Naive pipeline + evaluation harness (weeks 3–4)

**Goal:** a user can ask a question and get an answer end to end using the *simplest* retrieval (table names
only), safely, with live progress — and we can measure it. This is the baseline every later phase must beat.

## Inputs
- P0 outputs (auth, metered LLM client, Odoo DB, read-only role)
- `config/models.yaml` roles `generate_sql`, `summarize`

## Steps
1. **SQL safety**: `sql/validator.py` (allow-list, deny-listed functions, LIMIT injection), `sql/executor.py` (read-only transaction, timeout, row cap), `sql/sanity.py`. Security test suite (~100 cases).
2. **Domain + pipeline core**: `domain/models.py`, `domain/ports.py`, `pipeline/context.py`, `step.py`, `runner.py` with retry loop (max 2) and event emission.
3. **Naive steps**: `RetrieveSchema` strategy `dense_names` (embed table names only) and `full_schema` (when it fits), `GenerateSql`, `ValidateSql`, `Execute`, `Summarize`. Prompts as files with versions.
4. **Persistence**: migrations for `questions`, `question_events`, `feedback`; repositories.
5. **Questions API + SSE**: `POST /questions`, `GET /questions/{id}/events` (with replay), `GET /questions/{id}`, CSV export.
6. **Ask page**: question-composer (⌘K), pipeline-progress chips, answer-card, result-table (virtual scroll), sql-panel (highlighted, copy), tables-used chips, error card; `event-stream.ts`; spend pill refresh after answer.
7. **Own ERP question set v1**: 50 questions with gold SQL and gold tables across purchase/sales/stock/accounting; 10 unanswerable; 30 % test split.
8. **Eval harness**: `erp-eval run|compare`, result normalisation, failure classes, JSON results, cost per run from `llm_calls`.
9. **Baseline rows**: run `full_schema` (if it fits) and `dense_names` on `own-erp`, 3 runs each.

## Outputs
- Working Ask page with streaming progress and real answers
- `eval/data/own_erp.jsonl` (50), `eval/results/*.json`, `eval/results/ablation.md` rows 1–2
- Security suite in CI

## Definition of done (Gate 1)
- [ ] Validator passes 100 % of the security suite; read-only role tests green
- [ ] E2E (stub LLM): login → ask → table + SQL shown → spend pill updates
- [ ] Baseline numbers recorded with cost and latency
- [ ] Phase report includes 5 example failures and their failure class
