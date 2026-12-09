## Phase P2 report — Retrieval

### What was built
- **Schema cards** (`indexing/`): `introspect.py` (pg_catalog query, ~60 ms for 4,908 columns),
  `sampler.py`, `describer.py` (LLM describes each table, grounded in Odoo field help text;
  `config/overrides.yaml` for hand fixes), `indexer.py` (schema-hash skip, per-kind cleanup),
  `cli.py` (`make index`). Table `schema_cards` (pgvector 1024-d + generated `tsvector`).
- **Retrievers** (`retrieval/`, strategy pattern): `dense_names`, `card_retriever` (dense cards),
  `lexical` (BM25 in memory), `fusion` (reciprocal-rank fusion → `hybrid`), `rerankers` protocol with
  `local_models/reranker.py` (bge-reranker-v2-m3) and `retrieval/llm_reranker.py`.
- **Service** `services/schema_index.py`: holds catalog, cards, BM25 and the join graph; reloads after
  index jobs; degrades (logs `schema_cards_unavailable`) instead of failing when the card store is down.
- **Pipelines**: `config/pipelines/{dense_names,dense_cards,hybrid,hybrid_rerank,hybrid_llmrerank}.yaml`.
- **Schema page** (frontend): browse cards, search, `/` shortcut. Endpoints `GET /api/schema/tables`,
  `GET /api/schema/tables/{name}`, `GET /api/schema/status`, `POST /api/admin/index/rebuild` (202, background job).
- **External benchmark** `eval/schema_bench_run.py` (Snowflake schema-retrieval dataset: Spider, BIRD,
  BEAVER, LiveSQLBench). Results in `eval/results/schema-retrieval__*.json`.
- **Regression fixture** `backend/tests/fixtures/retrieval_frozen.json` + `tests/unit/test_retrieval_regression.py`.

### How to run
```
make up && make index            # first index: LLM describes 522 tables (~₹1.8); re-runs skip unchanged
make eval CONFIG=hybrid RUNS=3   # any ablation row; make eval-compare rebuilds ablation.md
```

### How to verify
- `make index` a second time → log `unchanged=522`, ₹0, ~26 s.
- `cd backend && uv run pytest tests/unit/test_retrieval_regression.py` → passes (hybrid recall@10 ≥ floor 0.7065 on 85 frozen questions; measured 0.726).
- Schema page lists 522 tables with descriptions and column lists.

### Test results
Backend unit + security 180 passed (`-m "not integration"`), integration 20 passed, frontend 16 passed.
Coverage 71 % overall; retrieval core: `lexical` 100 %, `fusion` 100 %, `join_graph` 90 %, `glossary` 95 %.
Pipeline steps that only run against the stack (`card_retriever`, `expand_joins`, `fetch_rules`) are
covered by integration + eval, not unit tests (lean-testing rule).

### Evaluation (own-erp dev, 70 q, 3 runs, `restrict_tables` on)
| Row | EX | Recall@10 | Complete set | Context tokens |
|---|---|---|---|---|
| full_schema (ceiling) | 74.7 ± 0.8 | n/a | 100 | 42,195 |
| dense_names | 13.8 | 38.7 | 19.0 | 1,850 |
| dense_cards | 40.2 ± 1.6 | 62.8 | 53.4 | 3,991 |
| hybrid | 44.8 | 72.2 | 58.6 | 3,689 |
| hybrid_rerank (bge) | 52.9 ± 0.8 | 79.9 | 69.0 | 4,809 |
| hybrid_llmrerank | 54.6 ± 0.8 | 86.6 | 70.7 | 1,243 |

**Which strategy wins and why.** Hybrid + LLM rerank. Descriptions are what make dense retrieval work
(names alone: 38.7 → cards 62.8 recall@10): Odoo names like `stock_quant` or `account_move` say little
to an embedding of "how much stock do we have". BM25 adds exact-word hits (`invoice`, `vendor`) →
hybrid 72.2. A reranker that reads question and card together fixes ordering: bge lifts recall@5 from
50.9 to 69.5; the LLM reranker reaches 86.6 with a third of the context, because it also *cuts* the list.
Examples from the dev runs:
- q34 "total of posted vendor bills per vendor" (gold `account_move`, `res_partner`): recall@10 is 0
  with names and with dense cards, and 1.0 with hybrid, because BM25 matches the exact words in the cards.
- q08 "units of Office Chair Black sold in confirmed orders" (gold: sale line, order, product,
  template): dense cards and hybrid both 0.5; the LLM reranker reaches 1.0 at recall@5.
- q10 "confirmed sales per customer country": names 0, dense cards 0.67, hybrid 1.0.
Remaining miss pattern: questions that need a table the question never names (`res_partner` for
"customer", `product_template` for product names) — fixed in P3 by rules and examples.

### External benchmark (schema retrieval only, recall@10)
**What it measures and what it does not.** The first runs searched the datasets' *bare* documents
(column headers + sample rows, no table name, no description). That measures the search methods with
our most important step — writing a card for every table — switched off, so it says little about
how the full system transfers to a new schema. Spider/BIRD are near-saturated anyway (≈ 4.5–7 tables
per database, so a top 10 holds almost all of them). On BEAVER (≈ 77 tables per database, cryptic
warehouse names) bare-document search finds about half the needed tables (BM25 + names 0.55, hybrid
0.50, hybrid + bge 0.64 on a 40-question sample).
**Corrective run (P4):** cards generated blind (no questions, no gold tables, one shot) for BEAVER and
LiveSQLBench-large with `eval/bench_cards.py`, then the same methods re-run on the cards. Both sets of
rows are in `README.md` § Benchmarks.

### Deviations from the plan and why
1. **BM25 in memory** (not Postgres `ts_rank`): 522 docs fit trivially; `ts_rank` is not BM25.
2. **No `module` filter**: Odoo module is not recoverable reliably from table names; retrieval works without it.
3. **Descriptions grounded in Odoo field help text** (re-describe cost ₹1.84; the hash format change re-described all tables once).
4. **`pg_catalog` introspection** instead of `information_schema`: identical rows, 60 ms vs > 10 s (it timed out under load).
5. **`restrict_tables` on in every row**, so `dense_names` was re-baselined from P1's 51.7 % to 13.8 % (P1's number was inflated by the model writing SQL from pretraining memory).
6. **External benchmark**: documents truncated to 1,500 chars; rerank rows on a 40-question sample per dataset (bge on CPU is 7–65 s/question). bge rows for BEAVER/LiveSQLBench re-run on the host GPU via llama.cpp (`make reranker-gpu`, eval only).
7. **Score cache** (`RERANK_CACHE`) for bge in evals, so repeated runs don't pay the CPU cost.

### Open issues carried forward
- 20-table description spot-check for the user (list in P4 notes).
- Retrieval misses for implied tables → addressed in P3.
