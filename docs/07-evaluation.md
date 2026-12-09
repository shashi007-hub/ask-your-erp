# 07 — Evaluation

Goal: one ablation table where each technique is added alone and scored on retrieval *and* end-to-end
accuracy, with cost and latency, so every gain is attributable.

## Suites

| Suite | Source | Measures | When |
| --- | --- | --- | --- |
| `own-erp` | Hand-written questions + gold SQL on the Odoo demo DB (50 by P1, 150 by P4) | Table/column recall, execution accuracy, refusal | Every phase |
| `schema-retrieval` | Snowflake SQL-Schema-Retrieval (Spider, BIRD, BEAVER, LiveSQLBench recast as retrieval) | Table/column recall@k | P2 onward |
| `bird-mini` | BIRD Mini-Dev (500) | Execution accuracy, with and without evidence | P3 onward |
| `beaver` | BEAVER (if terms allow) | Execution accuracy on real enterprise warehouses | P4 |
| `spider2-lite-sqlite` | Spider 2.0-Lite, SQLite subset only | Stretch | P4 optional |

`own-erp` format (`eval/data/own_erp.jsonl`):

```json
{"id": "pur-014", "question": "…", "gold_sql": "…", "gold_tables": ["purchase_order", "res_partner"],
 "module": "purchase", "difficulty": "join_rule", "answerable": true, "split": "dev"}
```

30 % of `own-erp` is `split: "test"` — never inspected while tuning.

## Metrics

- **Table recall@k / column recall@k** (k = 5, 10, 20) and **complete-set rate** (all gold tables retrieved).
- **Context size**: tables and tokens sent to the SQL model.
- **Execution accuracy (EX)**: normalised result set equals gold (sort rows, round floats to 4 dp, compare on
  gold columns only; rule documented in `eval/normalize.py`).
- **Valid-SQL rate**, **timeout rate**, **correct-refusal rate**.
- **Cost** (₹ per question, from `llm_calls`) and **p50/p95 latency**.

## Ablation ladder (one config file each in `config/pipelines/`)

1. `full_schema` — whole schema in the prompt (only where it fits)
2. `dense_names` — dense retrieval over table names only
3. `dense_cards` — + schema cards with descriptions and sample values
4. `hybrid` — + BM25 with reciprocal rank fusion
5. `hybrid_rerank` — + bge reranker (also `hybrid_llmrerank` as comparison)
6. `+joins` — + join-graph expansion
7. `+rules` — + glossary retrieval
8. `+examples` — + similar-example retrieval
9. `full` — + execution-guided self-correction and escalation model

## Running

```
erp-eval run --suite own-erp --config config/pipelines/hybrid.yaml --runs 3
erp-eval compare eval/results/*.json > eval/results/ablation.md
```

Each run writes `eval/results/<suite>__<config>__<timestamp>.json` with per-question outcomes, failure class
(`retrieval_miss | join_error | filter_error | rule_error | other`), cost and latency.

## Honesty rules

- Report BIRD with **and** without evidence.
- 3 runs per config on a fixed sample; report mean and spread.
- Compare with published numbers only when split, metric and evidence setting match.
- Inspect a sample of failures for gold-label errors and report how many.
