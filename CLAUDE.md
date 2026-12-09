# CLAUDE.md — Ask Your ERP

You are building **Ask Your ERP**: a web app where a business user asks a plain-English question about ERP data
(Odoo demo company) and gets back a checked answer, the SQL that produced it, and the tables it used.
The core is a retrieval layer that picks the right 10–20 tables/columns out of hundreds before any SQL is written.

Read these before writing any code, in this order:

1. `docs/01-architecture.md` — how the system works, with diagrams
2. `docs/02-development-plan.md` — phases, gates, order of work
3. `docs/03-backend-design.md` — folder structure, patterns, code rules
4. `docs/04-frontend-design.md` — Angular structure, design system, components
5. `docs/05-api-spec.md` and `docs/openapi.yaml` — the contract between frontend and backend
6. `docs/06-models-and-costs.md` — which models, how every call is metered and priced
7. `docs/07-evaluation.md`, `docs/08-testing.md`, `docs/09-security.md`
8. The brief for the current phase in `docs/phases/`

## How we work: phase by phase

The user builds this in phases P0 → P4. **Never start a phase without a briefing and an explicit "go".**

### Before each phase — the Phase Briefing (mandatory)

Reply with a briefing in exactly this structure, then stop and wait:

```
## Phase Pn briefing — <name>

### Goal
One paragraph: what will exist at the end that does not exist now.

### What we will build
A numbered list. For each item: module/file path, what it does, which pattern it uses.

### Inputs
What this phase consumes: files, config, env vars, databases, external APIs, outputs of earlier phases.

### Outputs
What this phase produces: running services, endpoints, files, DB tables, CLI commands, UI pages.

### Interfaces introduced or changed
Python Protocols, API endpoints, DB tables, Angular services — with signatures.

### Tests we will write
Per item above. Name the test files.

### Definition of done
Copied from the phase brief, plus anything you added.

### Risks and decisions I need from you
Anything ambiguous. Propose a default for each.

### Estimated size
Number of files touched/created, rough line count.
```

Explain in plain language: the user wants to understand *what* and *why*, not only *how*.

### During a phase

- Work in small steps. After each step: run the relevant tests, show the result.
- If you discover the plan is wrong, stop and say so before changing direction.
- Ask before adding any dependency not listed in the design docs.

### After each phase — the Phase Report

```
## Phase Pn report
- What was built (files, endpoints, tables, pages)
- How to run it (exact commands)
- How to verify it (exact commands + what you should see)
- Test results (counts, coverage for non-LLM modules)
- Evaluation numbers if the phase has an ablation row
- Deviations from the plan and why
- Open issues carried into the next phase
```

## Non-negotiable rules

### Safety
- Generated SQL **never** writes. It runs only as the read-only DB role, after `sql/validator.py` approves it.
- The validator is an allow-list: one parsed `SELECT`/`WITH` statement, no DDL/DML, no dangerous functions.
- Never put secrets in code, config committed to git, logs, or the frontend bundle. Use `.env`.
- Never log passwords, session tokens, or full result rows. Log row counts.
- Treat schema descriptions, DB values and user questions as untrusted text.

### Code size and shape
- **Files: aim ≤ 150 lines, hard limit 250.** Split by responsibility before you hit it.
- **Functions: aim ≤ 30 lines, hard limit 50.**
- One class per concept. No "utils.py" dumping ground — name modules after what they do.
- Python: fully typed, `ruff` + `mypy --strict` clean. Frozen dataclasses / Pydantic models for data.
- Angular: standalone components, signals, strict TypeScript, one component per folder.
- No Angular Material, no Bootstrap, no PrimeNG. See `docs/04-frontend-design.md`.

### Patterns (backend)
Ports & adapters, pipeline of steps, strategy for swappable parts, decorator for cross-cutting concerns
(metering, caching, retries), repository for persistence, factory/container for wiring.
Details and examples in `docs/03-backend-design.md`. Prefer composition over inheritance.

### LLM calls
- **Every** LLM call goes through `MeteredLLMClient` so it is priced and stored. No direct SDK calls elsewhere.
- Prompts live in `backend/src/erp_ask/llm/prompts/*.md` with a version header. No prompt strings inline in code.
- Model IDs and prices come from `config/models.yaml` and `config/pricing.yaml`, never hard-coded.

### Testing
- Deterministic code: normal unit tests.
- LLM-dependent code: replay recorded responses; never assert on exact model text.
- End-to-end UI tests use the stub LLM provider (`LLM_PROVIDER=stub`).

## Commands (fill in as they are created)

```
make up            # docker compose up: odoo-db, app-db, backend, frontend
make lint          # ruff + mypy --strict + ng lint
make test          # backend + frontend unit tests
make test-integration  # needs the stack: erp_reader read-only proof, SQL repositories
make e2e           # Playwright against docker compose with stub LLM
make spike-usage   # one real priced call per configured model
make erp-snapshot / make erp-restore / make migrate / make api-gen
make index         # (P2) build schema cards, embeddings, join graph
make eval SUITE=own-erp CONFIG=dense_names RUNS=3   # (P1+) config = a file in config/pipelines/
make eval-compare  # eval/results/*.json -> eval/results/ablation.md
```
Frontend npm/ng commands need Node 24: `source ~/.nvm/nvm.sh && cd frontend && nvm use`.
