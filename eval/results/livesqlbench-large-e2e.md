# LiveSQLBench-large v1 — end to end

Run 2026-12-11, one run per setup, the 332 read-only (Query) tasks of 18 databases
(`make lsb-eval`). Summary: `livesqlbench-large.json`. Raw per-task results:
`eval/results/livesqlbench/` (git-ignored). Total spend ₹114.6 for 1,328 task runs, plus ₹1.2 to
rebuild the schema cards with JSON keys. No provider failures.

## What was run

- **Tasks:** every `Query` task of LiveSQLBench-large v1. The 148 `Management` tasks change data,
  which this system never does, and are left out. Gold SQL came from BIRD by email (it is not
  public). All 332 gold queries run on our copy of the databases and return rows.
- **Databases:** 18 PostgreSQL databases, 47–60 tables each (971 in all, about 2 million rows),
  loaded from the official dumps and read through the read-only role.
- **`lsb_app`:** the app pipeline (`full_llmrerank`: hybrid search, LLM reranker, join graph,
  3 glossary rules, retries) on schema cards written blind (generic describe prompt; the
  benchmark's hand-written column descriptions are not used). The database's knowledge base
  (LiveSQLBench's "HKB") is loaded as the glossary, the same way Odoo's business rules are.
- **`lsb_full_schema`:** every table of the database in the prompt (about 54), same SQL prompt,
  models, retries and glossary rules. Only the table selection differs.
- **`_nokb`:** the same two setups with the knowledge base off (0 rules).
- **Models:** DeepSeek v4.1 flash writes the SQL, GLM 5.3 on the second retry; GLM 5.3 flash
  reranks and summarises.
- **Scoring:** LiveSQLBench's official check for Query tasks (`eval/livesqlbench/scoring.py`):
  comments, `DISTINCT` and `ROUND` are stripped from both queries, numbers rounded to 2 decimals,
  rows compared as sets unless the task says order matters, an empty result fails.

## Results

| Setup | Knowledge base | EX | Gold tables in prompt | Tables shown | Refused | ₹ / task | p50 s |
|---|---|---|---|---|---|---|---|
| `lsb_app` | on | **13.9 %** | 49.1 % | 3.0 | 27.1 % | 0.088 | 3.6 |
| `lsb_full_schema` | on | **18.4 %** | 100 % | 54.1 | 20.2 % | 0.115 | 2.7 |
| `lsb_app_nokb` | off | 7.5 % | 48.8 % | 3.0 | 32.2 % | 0.069 | 3.1 |
| `lsb_full_schema_nokb` | off | 7.2 % | 100 % | 54.1 | 38.6 % | 0.073 | 1.9 |

Published for LiveSQLBench-large (leaderboard, different setup): Claude Opus 4.6 33.96 %,
GPT-5.3-codex 29.38 %. As far as we can tell those runs use the benchmark's own schema prompt,
which ships with three sample rows per table and hand-written descriptions of every column and
JSON field (we have not confirmed their exact setup). Ours is blind and uses a smaller, cheaper
model, so the numbers show where we stand, not a like-for-like ranking.

## Reading it

1. **The knowledge base is the biggest factor.** It almost doubles the app (7.5 % → 13.9 %,
   paired 25 vs 4 tasks, p < 0.001) and more than doubles the whole schema (7.2 % → 18.4 %,
   41 vs 4). The questions use defined terms ("severe soiling", "electrical integrity failure")
   whose formulas live only there. Same lesson as BIRD's hints and Odoo's glossary.
2. **Table selection is the app's weak step here, and it is the reranker.** The gold tables reached
   the SQL prompt for only 49 % of tasks. Of the app's 90 refusals, 75 had a needed table missing.
   The LLM reranker keeps about 3 tables per question (one in eight tasks gets a single table).
   With the knowledge base, the whole schema beats the app by 4.5 points (22 tasks only it gets
   right vs 7, p = 0.008). Without it they tie (8 vs 9).
3. **When the app does get every table, it does better than the whole schema:** 26 % (43 of 163)
   against 18 % (61 of 332). The smaller prompt helps. So the lever is retrieval recall, not the
   idea of selecting tables.
4. **The README's retrieval figure (0.91 recall@10 here) is not what the app runs.** That number
   is the reranker's picks *topped up* with the next search results to 10 tables, a variant that
   exists only in the retrieval benchmark (`eval/schema_bench_system.py`). The app keeps the
   reranker's picks alone. Adding top-up to the app pipeline is the obvious next experiment.
5. **Most of the data sits in JSON documents: 223 of 332 gold queries read JSON keys.** Without
   key discovery (below) the model saw only `elec_perf_snapshot jsonb` and refused. With it, JSON
   tasks score about the same as the rest (app 13.5 % vs 14.7 %).
6. **What stays wrong:** even with every table in the prompt, 198 of the whole schema's 271 wrong
   answers ran fine and returned different rows. Typical causes, from reading samples:
   - **dirty values:** 'Certified', ' certified', 'H-1B' vs 'h-1b'. Gold queries normalise with
     `LOWER(TRIM(...))`; the app compares exactly because it never saw the values (below);
   - **knowledge-base formulas applied differently:** a different threshold, a different average;
   - **near misses the metric counts as wrong:** one extra column, three extra rows, or
     `real` columns cast to `numeric` instead of `double`, which moves the second decimal
     (755326.64 vs .63).

## Bugs this run found (fixed before the numbers above)

1. **Join hints assumed every key is `id`.** The join graph wrote `child.col = parent.id`, Odoo's
   convention. 67 of BIRD's 87 foreign keys and nearly all of LiveSQLBench's point elsewhere
   (`plants.modhook = panel_models.modkey`), so the model was told to join on columns that do not
   exist. The catalog now reads the referenced column, and prompts show `-> panel_models.modkey`.
   No Odoo key is affected (all 1,852 point at `id`).
2. **Mixed-case names were always rejected.** The validator lowercased every table name, while the
   allowed tables kept their case, so even a correctly quoted `"DataFlow"` failed the "only the
   tables you were shown" rule. 15 of the 18 databases have such tables. The validator now follows
   Postgres (quoted names keep their case), prompts show such names in double quotes, and the
   retry message says how to write them. Odoo names are all lowercase: no change there.

## New: JSON key discovery

A `jsonb` column declares no structure, so the keys a query needs exist only in the stored
documents. The indexer now reads up to 200 rows of each JSON column and keeps the key paths and
value types, never values (`indexing/json_keys.py`). Keys that look like data (ids, odd text, more
than 40 at one level) collapse to `*`. The SQL writer sees
`elec_perf_snapshot jsonb {efficiency {soil_loss_pct number, ...}, ...}`, cards list the key names
for search, and the describer sees them. On the first database, before the full run, this took the
whole schema from 2 to 9 of 20 and the app from 3 to 5.

## Known gaps, not fixed in this run

- **Reranker recall** (point 2 and 4): try top-up in the app pipeline, or let the reranker see the
  card's columns instead of the first 160 characters of the description.
- **Value sampling is tuned for Odoo:** it samples only `character varying` columns whose values
  are lowercase codes. LiveSQLBench's status columns are `text` with values like 'Certified', so
  the model never sees them.
- **Odoo side effects:** Odoo's translatable `name` columns will now show `jsonb {en_US text}`,
  and the next `make index` re-describes those tables. `own-erp` needs one rerun to confirm no
  regression.
- One run per setup; no audit of the gold SQL.
