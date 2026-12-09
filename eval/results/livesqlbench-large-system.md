# LiveSQLBench-large — full retrieval system (cards + docs + rerank + join graph)

Source: `schema-system__livesqlbench_large_table.json` (`eval/schema_bench_system.py`), same
40-question sample for every row (1 question ≈ 2.5 points); 18 databases, ~54 tables each.
"LLM" = the LLM reranker's picks, then the rest of the hybrid pool in order (it keeps ~3 tables).

## Recall at each cut-off (does the reranker's top 10 lose tables?)

| Cards | Method | @10 | @20 | @30 | @40 (pool = ceiling) |
|---|---|---|---|---|---|
| blind | hybrid | 0.780 | 0.905 | 0.937 | 0.981 |
| blind | hybrid + bge | 0.813 | 0.939 | 0.960 | 0.981 |
| blind | hybrid + LLM | **0.908** | 0.943 | 0.951 | 0.981 |
| + official docs | hybrid | 0.785 | 0.895 | 0.941 | 0.983 |
| + official docs | hybrid + bge | 0.818 | 0.948 | 0.983 | 0.983 |
| + official docs | hybrid + LLM | 0.893 | 0.948 | 0.971 | 0.983 |

- The 40-table pool holds 98 % of the needed tables: search finds them; **the cut at 10 loses
  10–20 points**, which a top 20 recovers (0.90–0.95).
- The LLM reranker keeps only ~3 tables per question. Scored on its picks alone it reached 0.82
  (earlier run); **topped up with the next hybrid results to 10 it reaches 0.91**, the best top 10.
- **Official column docs make no measurable difference** here (all within ±1 question). Table
  descriptions written with and without them read almost the same; LiveSQLBench names are already
  readable. Docs cost ₹14.81 for 961 cards.

## Join graph on each method's top 10 (generic settings; app settings add nothing here)

| Cards | Method | top 10 | + joins | same-size control | tables added |
|---|---|---|---|---|---|
| blind | hybrid | 0.780 | 0.818 | 0.786 | 0.53 |
| blind | hybrid + bge | 0.813 | **0.858** | 0.813 | 0.78 |
| blind | hybrid + LLM | 0.908 | 0.908 | 0.908 | 0.38 |
| + docs | hybrid | 0.785 | 0.845 | 0.804 | 0.55 |
| + docs | hybrid + bge | 0.818 | 0.855 | 0.818 | 0.83 |
| + docs | hybrid + LLM | 0.893 | 0.905 | 0.893 | 0.48 |

FK joins add +3 to +5 points over the control for hybrid and bge (they find the linking tables the
words do not point to); after the LLM top-up they add ~0–1 point, the tables are already there.

## Ladder (recall@10)
bare documents hybrid 0.69 → blind cards hybrid 0.77 → + LLM rerank (topped up) 0.91
→ top 20 instead of 10: 0.94.

## For the app (not changed yet; needs an Odoo eval to confirm)
1. Top up the LLM reranker's picks with the hybrid order (the app uses its picks only).
   Confirmed on BEAVER (0.66 → 0.81 at top 10, `beaver-analysis.md` section 6); still untested on Odoo.
2. Generalise the join graph's link-table rule (it only recognises Odoo `header_line` / `_rel` names).
