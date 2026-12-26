# Ask Your ERP

Ask a plain-English question about an ERP (the Odoo 20 demo company) and get back a checked answer,
the SQL that produced it, and the tables it used. Every model call is metered and priced.

**Companion site:** https://shashi007-hub.github.io/ask-your-erp/ — the story, interactive
benchmarks, costs, the evaluation method, and a plain-language guide to
[evaluating RAG systems](https://shashi007-hub.github.io/ask-your-erp/rag-eval.html).
The site is static, built from `site/` and deployed by `.github/workflows/pages.yml`.

## The problem

Odoo has **522 tables**. A question like *"top 5 products by revenue in confirmed sales orders"*
needs four of them (`sale_order_line`, `sale_order`, `product_product`, `product_template`), and
none of those names appear in the question. Writing the SQL is the easy part; the hard part is
finding the right handful of tables, and the business rules ("confirmed" means `state = 'sale'`),
before any SQL is written. Sending the whole schema works on a demo but does not scale: it is
~42,000 tokens per question here, and real ERPs are larger.

This project builds a retrieval layer for that and measures, one component at a time, what each
part is worth.

## How it works

```mermaid
flowchart LR
  q([Question]) --> r[Hybrid search<br/>bge-m3 + BM25 over<br/>522 schema cards]
  r --> rr[LLM reranker<br/>keeps up to 15 tables]
  rr --> j[Join graph<br/>exact FK conditions]
  j --> g[Business rules + examples<br/>glossary cards]
  g --> w[LLM writes SQL<br/>only over those tables]
  w --> v{Validator<br/>one SELECT, allow-listed<br/>tables and functions}
  v -->|ok| x[(Odoo DB<br/>read-only role)]
  v -->|rejected| w
  x --> s[Sanity + fan-out check] -->|suspicious| w
  s --> a([Answer + SQL + tables + cost])
```

- **Offline:** every table gets a *schema card*: its name, an LLM-written description, key columns
  and sample code values. Cards are embedded locally (bge-m3) and indexed for keyword search.
- **Online:** hybrid search picks 40 candidates, an LLM reranker keeps the needed ones, the FK join
  graph adds exact join conditions, matching business rules and worked examples are added, and the
  SQL writer sees only those tables.
- **Safety:** models suggest; code decides what runs. SQL runs only after an allow-list validator
  approves it, as a read-only Postgres role that cannot see password or token columns.

Details: [`docs/01-architecture.md`](docs/01-architecture.md).

## Results

Own Odoo question set: 100 hand-written questions with reference SQL (70 dev / 30 test, 15
unanswerable). **Correct** = the SQL returns the same rows as the reference SQL.

| Pipeline (dev split, 3 runs) | Correct | All needed tables in prompt | Prompt tokens |
| --- | --- | --- | --- |
| Search on table names only | 13.8 % | 19.0 % | 1,850 |
| + schema cards | 40.2 % | 53.4 % | 3,991 |
| + BM25 hybrid | 44.8 % | 58.6 % | 3,689 |
| + bge reranker | 52.9 % | 69.0 % | 4,809 |
| + join conditions | 54.6 % | 69.0 % | 4,821 |
| + business rules | 59.8 % | 84.5 % | 5,562 |
| + worked examples | 75.9 % | 94.8 % | 6,213 |
| **App** (LLM reranker, self-correction, prompt v2) | **85.6 %** | 94.8 % | **3,648** |
| Whole schema in the prompt (prompt v2) | 81.0 % | 100 % | 42,195 |

On the held-out **test split** the app scores **92.6 %** (prompt v2). The app beats sending the
whole schema while using about a twelfth of the prompt. Full tables:
[`eval/results/ablation.md`](eval/results/ablation.md), notes in
[`eval/results/ablation-notes.md`](eval/results/ablation-notes.md), every wrong answer classified
in [`eval/results/failure-analysis.md`](eval/results/failure-analysis.md).

**Public benchmarks (table retrieval, recall@10):** LiveSQLBench-large 0.91 and BEAVER 0.81 with
blind cards + hybrid search + LLM reranker with top-up (40-question samples). See
[`eval/results/retrieval-summary.md`](eval/results/retrieval-summary.md).

**Cost:** about ₹0.07 per answered question (~₹7 per 100), p50 ~4.5 s. Describing all 522 tables
once cost ₹3.39. Search and embeddings run locally and are free.

## Run it

Needs Docker, [uv](https://docs.astral.sh/uv/) and Node 24 (`frontend/.nvmrc`).

```bash
cp .env.example .env      # set SARVAM_API_KEY, SESSION_SECRET (openssl rand -hex 32), passwords
make up                   # Odoo + demo data (first run ~3–5 min), both DBs, backend :8000, frontend :4200
make index                # describe + embed the schema (once; a few ₹ of LLM calls)
```

Open http://localhost:4200 (no login needed). To change the budget, log in at `/login` as `demo`
with `DEMO_PASSWORD` from `.env`. To host it publicly, see [docs/10-deployment.md](docs/10-deployment.md).
No API key? Set `LLM_PROVIDER=stub` to click through the UI with scripted answers.

| Command | What it does |
| --- | --- |
| `make lint` / `make test` | ruff + mypy strict + ESLint / backend pytest + frontend Vitest |
| `make test-integration` | against the running stack (proves the read-only role cannot write or read secrets) |
| `make e2e` | Playwright main flows on the stub LLM |
| `make eval CONFIG=full_llmrerank RUNS=3 SPLIT=dev` | one pipeline config on the own question set (real LLM, costs ₹) |
| `make eval-compare` | rebuild `eval/results/ablation.md` from every result file |
| `make site-usage && make site` | rebuild `site/data.json` from the result files |
| `make site-serve` | preview the companion site on http://localhost:8765 |

## Repository layout

| Path | Contents |
| --- | --- |
| `backend/` | FastAPI app: retrieval, pipeline steps, SQL validator, metered LLM client, eval runners |
| `frontend/` | Angular app (standalone components, signals, no UI library) |
| `config/` | models, prices, pipeline configs (`config/pipelines/*.yaml`, one per ablation row), glossary |
| `eval/` | question set, result files and write-ups |
| `site/` | the static companion site (GitHub Pages) |
| `docs/` | architecture, plan, backend/frontend design, API, models and costs, evaluation, testing, security |
| `infra/` | SQL for the read-only role, helper scripts |

## Limitations

- **Small, self-written question set.** 100 questions written by the same person who wrote the
  business rules and examples; the examples overlap with some question patterns.
- **Odoo-specific context.** Rules, examples and join-graph heuristics are written for Odoo; another
  ERP needs its own glossary.
- **Contamination.** Models have seen Odoo's schema in training. The validator only allows tables
  that retrieval put in the prompt, so retrieval misses are not hidden by the model's memory.
- **External benchmarks, end to end.** BIRD Mini-Dev (2024, PostgreSQL, small schemas): the app
  scores 54.9 % EX vs 56.2 % for the whole schema, both with hints, a tie within noise
  (`eval/results/bird-minidev-2024.md`). LiveSQLBench-large (about 54 tables per database, data in
  JSON, deliberately messy values): 13.9 % for the app vs 18.4 % for the whole schema, with the
  knowledge base; the best published plain-model scores are about 34 %. There the app's reranker
  keeps about 3 tables and the needed ones reach the prompt only 49 % of the time
  (`eval/results/livesqlbench-large-e2e.md`).
- **The retrieval figures above are not the app's own.** The 0.91 / 0.81 recall@10 use the
  reranker's picks topped up to 10 tables from search, which the app pipeline does not do yet.
- **Demo data is small**, so some aggregates are trivially small.

## Docs

`CLAUDE.md` (working rules) · `docs/01`–`09` · `docs/phases/` (one brief per phase) ·
`docs/reports/` (phase reports) · `docs/future-improvements.md`.
