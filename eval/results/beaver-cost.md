# BEAVER — what each question costs at top 10 / 20 / 30 / 40 tables

Sources (2026-12-08):
- `schema-cost__beaver.json` (`python -m erp_ask.eval.schema_bench_cost --subset beaver`): all 209
  questions ranked by hybrid search over the blind cards; no LLM calls, prompt sizes estimated
  the way the app does (4 characters per token) and priced from `config/pricing.yaml`.
- `schema-system__beaver.json` and the `llm_calls` table: the 40 real LLM reranker calls of the
  top-up run (see `beaver-analysis.md`, section 6).

BEAVER has 463 tables in 6 databases (20 to 175 tables each, 106 on average per question's database).

## 1. The SQL writer's prompt at each cut-off

Model: `deepseekv4.1-flash-1017` (₹14 / 1M input, ₹55 / 1M output), 75 output tokens per answer
(the app's average). Two ways to show a table:
- **columns**: the app's format, `table(col, col, …)`. BEAVER has no types or foreign keys.
- **columns + 3 rows**: the same plus three sample rows, which helps the model with value formats.

| Tables sent | Recall (209 q) | Prompt tokens, columns | ₹ / question | Prompt tokens, + 3 rows | ₹ / question |
|---|---|---|---|---|---|
| top 10 | 0.69 | 1,257 | 0.0217 | 3,560 | 0.0540 |
| top 20 | 0.83 | 1,967 | 0.0317 | 5,699 | 0.0839 |
| top 30 | 0.91 | 2,561 | 0.0400 | 7,684 | 0.1117 |
| top 40 | 0.94 | 3,110 | 0.0477 | 9,278 | 0.1340 |
| whole database (avg 106 tables) | 1.00 | 5,904 | 0.0868 | 16,487 | 0.2349 |

Top 30/40 average slightly under 30/40 tables: three databases have only 20–37 tables.
Each extra table adds about 60–70 prompt tokens in the column format (≈ ₹0.001), about 200 with rows.

## 2. Retrieval steps

| Step | Runs on | ₹ / question | Time / question |
|---|---|---|---|
| Question embedding (bge-m3) | local CPU | 0 | ~0.3 s (with BM25 and fusion) |
| BM25 keyword search | local CPU | 0 | < 1 ms |
| bge reranker (bge-reranker-v2-m3), top 40 | local CPU (Docker, Apple M4) | 0 | **~65 s** |
| LLM reranker (`glm5.3-flash`), top 40 | Sarvam API | **0.0289** | 1.7 s avg, 3.2 s p95 |

LLM reranker, measured on 40 calls: 1,860 prompt tokens (40 table names + card descriptions) and
84 output tokens each, ₹1.16 in total. It keeps 4.15 tables per question on average.

## 3. Whole pipeline per question (column format)

Search → (reranker) → SQL writer → answer summary (`glm5.3-flash`, ₹0.0086 average in the app).

| Pipeline | Recall | ₹ retrieval | ₹ SQL | ₹ total | ₹ per 1,000 q | Extra time |
|---|---|---|---|---|---|---|
| hybrid, top 10 | 0.69 (0.66\*) | 0 | 0.0217 | 0.030 | 30 | — |
| hybrid, top 20 | 0.83 (0.86\*) | 0 | 0.0317 | 0.040 | 40 | — |
| hybrid, top 30 | 0.91 (0.92\*) | 0 | 0.0400 | 0.049 | 49 | — |
| hybrid, top 40 | 0.94 (0.94\*) | 0 | 0.0477 | 0.056 | 56 | — |
| hybrid + bge, top 10 | 0.72\* | 0 | 0.0217 | 0.030 | 30 | +65 s CPU |
| **hybrid + LLM + top-up, top 10** | **0.81\*** | 0.0289 | 0.0217 | 0.059 | 59 | +1.7 s |
| whole database | 1.00 | 0 | 0.0868 | 0.095 | 95 | — |

\* the 40-question sample of the reranker run; numbers without \* are all 209 questions.

Not included: SQL retries after a failed query (each adds one more SQL call; the escalation model
`glm5.3` costs about ₹0.80 per call). Prompt caching saves little here: only the fixed prompt text
(~300 tokens) repeats between questions.

## 4. One-time indexing cost

- Table cards (blind descriptions, `glm5.3-flash`): about **₹3.5** for 463 tables. Estimated: the
  card run that made BEAVER's and LiveSQLBench-large's cards cost ₹10.86 for 180 calls of 8 tables,
  and BEAVER was 58 of them.
- Table embeddings: local bge-m3, ₹0 (CPU time, cached in `eval/.cache/bench_embeddings`).

## What this means

1. **On BEAVER, sending more tables is cheaper than reranking.** In the column format a table costs
   about ₹0.001, so the LLM reranker call (₹0.029) is worth about 25 extra tables. Hybrid top 30
   (₹0.049, recall 0.91–0.92) costs less than LLM + top-up at 10 (₹0.059, recall 0.81) and finds more.
2. **Even the whole database is affordable here** (₹0.095 per question, 5,900 tokens), unlike Odoo, where
   the full schema is 42,000 tokens.
3. **Recall is not accuracy.** More tables also means more wrong tables for the SQL writer to
   choose from. On Odoo, the whole schema answered 77.8 % against 85.2 % for the app (held-out test
   split). BEAVER execution accuracy was not measured, so the best cut-off is still open.
4. **The balance changes with wide tables or sample rows.** With 3 sample rows, top 30 costs ₹0.112
   against ₹0.083 for LLM + top-up at 10 (0.0289 + 0.0540). On large, wide schemas the reranker pays
   for itself; on narrow ones a bigger cut is the cheaper way to recall.
5. **The bge reranker is free in rupees but not in time:** ~65 s of CPU per question here, for +6
   points at top 10. Not usable in the app on CPU.
