# Table retrieval — best results per benchmark (as of 2026-12-08)

Metric: **recall@k**, the share of the tables the gold SQL needs that are in the first k tables we
keep. "Pool" is recall@40, the candidates a reranker chooses from: a ceiling, not a result.

| Benchmark | Best top 10 | What produced it | Top 20 | Pool (top 40) | Details |
|---|---|---|---|---|---|
| Spider / BIRD | ~1.00 | hybrid search, bare documents | 1.00 | 1.00 | `schema-retrieval__20261208-spider-bird-cpu.json` |
| LiveSQLBench-large | **0.91\*** | blind cards + hybrid + LLM reranker + top-up | 0.94 | 0.98 | `livesqlbench-large-system.md` |
| BEAVER | **0.81\*** | blind cards + hybrid + LLM reranker + top-up | 0.88 | 0.94 | `beaver-analysis.md` §6 |
| Own Odoo (test split) | 0.94 at **top 5** | app pipeline (`full_llmrerank`) | — | — | `test-split/README.md` |

\* 40-question samples (1 question ≈ 2.5 points). Without a reranker, on every question:
LiveSQLBench-large 0.77–0.81 (cards + hybrid, + join graph), BEAVER 0.69 (cards + hybrid).

## The ladder (recall@10)

| Step | LiveSQLBench-large | BEAVER |
|---|---|---|
| Bare documents, hybrid | 0.69 | 0.50 |
| + blind cards | 0.77 | 0.69 (0.66 on the sample) |
| + bge reranker (local) | 0.81 | 0.72\* |
| + FK join graph | 0.86 | n/a (no foreign keys) |
| + LLM reranker, topped up | 0.91\* | 0.81\* |

## What "top-up" is
The LLM reranker reads the hybrid top 40 and returns only the tables it judges necessary (3–4 per
question). Scored on those alone it loses needed tables it was unsure about. Top-up keeps its picks
first, then fills the remaining slots with the hybrid ranking, skipping picks
(`backend/src/erp_ask/eval/schema_bench_system.py`: `picks + [k for k in pool if k not in picks]`). No extra LLM call.
The gain over hybrid comes from needed tables the LLM lifts from ranks 11–40 into the top 10.

## Takeaways
- Search finds the tables (pool 0.94–0.98); losses happen at the cut. Rerank, or keep more tables.
- On narrow schemas keeping more tables is cheaper than reranking (`beaver-cost.md`): hybrid top 30
  reaches 0.91 on BEAVER for less than LLM + top-up at 10. Recall is not answer accuracy, though:
  more tables also means more wrong ones in the SQL prompt.
- Questions that need many tables are where a fixed top 10 fails (BEAVER 7+ tables: 0.38).
  A cut that grows with the question is untested.
- Not compared with published results: splits and settings differ (see `docs/07-evaluation.md`,
  honesty rules).
