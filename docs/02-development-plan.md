# 02 — Development plan

About 12 weeks part-time, five phases, two gates. Each phase has a brief in `docs/phases/`.
Claude Code gives a **Phase Briefing** before each phase and a **Phase Report** after (see `CLAUDE.md`).

```mermaid
flowchart LR
  P0[P0 Foundation<br/>weeks 1-2] --> P1[P1 Naive pipeline + eval<br/>weeks 3-4]
  P1 --> G1{{Gate 1<br/>safe baseline}}
  G1 --> P2[P2 Retrieval<br/>weeks 5-6]
  P2 --> P3[P3 Joins, rules, UI<br/>weeks 7-9]
  P3 --> P4[P4 Evaluate and ship<br/>weeks 10-12]
  P4 --> G2{{Gate 2<br/>full ablation}}
```

## Phases at a glance

| Phase | Goal | Main outputs | Gate / ablation row |
| --- | --- | --- | --- |
| **P0 Foundation** | Everything runs; user can log in; LLM calls are metered | docker compose (Odoo + demo data, app DB, backend, frontend); auth; Angular shell with modern UI kit; `MeteredLLMClient`; spend pill + basic spend page | — |
| **P1 Naive pipeline + eval harness** | Ask a question end to end with the *simplest* approach, safely; measure it | read-only executor; SQL validator; naive pipeline (table names only); SSE; ask page; 50 own ERP questions with gold SQL; eval CLI | **Gate 1**: validator 100% on security suite, read-only proven, 50 questions + baseline row |
| **P2 Retrieval** | Find the right tables | introspection; schema cards; LLM descriptions (cached); bge-m3 embeddings; BM25; fusion; reranker; "why these tables" data | rows 2–5 |
| **P3 Joins, rules, product UI** | Connect tables correctly, apply business rules, polish UX | join graph; glossary + examples retrieval; self-correction; history; schema explorer; full spend dashboard; feedback | rows 6–9 |
| **P4 Evaluate and ship** | Numbers and a demo | BIRD Mini-Dev, schema-retrieval benchmark, BEAVER (if available); 150 own questions; README with results table; demo recording | **Gate 2**: ablation table complete |

## Order inside each phase

1. Interfaces first (Protocols, Pydantic schemas, OpenAPI paths).
2. Tests for deterministic parts.
3. Adapters and implementation.
4. Wire into the container and API.
5. Frontend for that slice.
6. Run eval (from P1 on) and record the ablation row in `eval/results/`.

## Cross-cutting from day one

- `MeteredLLMClient` and the `llm_calls` table exist before the first real LLM call.
- Structured JSON logs with a `request_id` / `question_id`.
- Stub LLM provider for tests and e2e.
- CI: ruff, mypy, pytest, frontend lint + unit tests.

## What "done" means for the whole project

- A reviewer can `make up`, log in as the demo user, ask 10 sample questions, see answers with SQL and tables,
  and see exactly how much each question cost.
- `eval/results/ablation.md` shows every technique's effect on retrieval and execution accuracy, with cost.
- No file over 250 lines; mypy strict and ruff clean; security test suite green.
