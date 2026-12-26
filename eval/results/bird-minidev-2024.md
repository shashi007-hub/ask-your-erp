# BIRD Mini-Dev (2024 release, PostgreSQL) — end to end

Run 2026-12-11, one run per setup, 495 questions each (`make bird-eval`, `--release 2024`).
Summary: `bird-minidev.json`. Raw per-question results: `eval/results/bird/minidev-2024/` (git-ignored).
Total spend ₹37.86 for 1,980 question runs (index cards ₹0.2). No provider failures.

This replaces the 2026-12-10 run (app 51.7 %, whole schema 54.3 % with hints), which had a bug in
the join hints (see "Fixes since the first run"). Its raw results are kept in
`eval/results/bird/minidev-2024-joinbug/`.

## What was run

- **Questions:** the original BIRD Mini-Dev, PostgreSQL dialect (147 simple / 246 moderate /
  102 challenging), the release BIRD's published scores use. Questions 137 and 138 are listed twice
  in BIRD's file and are kept once (498). Three card_games gold queries return more than 10,000 rows
  (our row cap) and are not scored, which leaves 495.
- **`bird_app`:** the app pipeline (`full_llmrerank`: hybrid search, LLM reranker, join graph,
  retries) on schema cards written blind (generic describe prompt, before any question was seen).
  BIRD has no glossary or examples, so the two steps that carry most of the gain on Odoo are off.
- **`bird_full_schema`:** every table of the database in the prompt (BIRD databases have 3–13 tables).
  Same SQL prompt, models and retries. Only the table selection differs.
- **Models:** the SQL is written by DeepSeek v4.1 flash, with GLM 5.3 on the second retry. Reranking
  and summaries use GLM 5.3 flash.
- **Scoring:** strict means BIRD's official EX (same set of rows, columns in order). Lenient allows
  extra columns.

## Results

| Setup | Hints | Strict EX | Lenient | Simple | Moderate | Challenging | Gold tables in prompt | Refused | ₹ / q | p50 s |
|---|---|---|---|---|---|---|---|---|---|---|
| `bird_app` | on | **54.9 %** | 60.0 % | 65.3 % | 52.8 % | 45.1 % | 88.5 % | 2.6 % | 0.023 | 2.2 |
| `bird_full_schema` | on | **56.2 %** | 61.0 % | 68.7 % | 53.3 % | 45.1 % | 100 % | 1.0 % | 0.016 | 1.4 |
| `bird_app` | off | 31.9 % | 36.8 % | 46.9 % | 28.9 % | 17.6 % | 85.5 % | 10.3 % | 0.023 | 2.2 |
| `bird_full_schema` | off | 32.9 % | 37.6 % | 49.0 % | 29.3 % | 18.6 % | 100 % | 9.7 % | 0.014 | 1.4 |

Published, same questions and dialect, whole schema plus hints (BIRD Mini-Dev README, 2024 models):
GPT-4 35.8 %, GPT-4 Turbo 36.0 %, GPT-3.5 Turbo 27.4 %. These are 2024 models against 2026 models,
so the comparison only shows that the setup is sound, not that the system is better than theirs.
The current Mini-Dev PostgreSQL leaderboard reaches about 89 % with frontier models and
multi-candidate, execution-checked generation; recent single systems report 57–73 %.

## Reading it

1. **The hints are the biggest factor: +23 points.** BIRD's hints spell out the business meaning
   ("eligible free rate = Free Meal Count / Enrollment"). That is the job the glossary does on Odoo,
   and it fits what `own-erp` showed: rules and examples carry most of the gain.
2. **On small schemas, the app now ties the whole schema.** It is 1.3 points behind with hints and
   1.0 without. Paired, the app alone gets 26 questions right and the whole schema alone 32
   (exact McNemar p = 0.51; without hints 26 vs 31, p = 0.60): no real difference. A BIRD database
   fits in the prompt whole (about 7 tables), so selecting tables can only drop a needed one:
   11.5 % of the time it did. The reranker keeps about 2 tables. Odoo is the opposite case: the
   whole schema needs 42k tokens, and the app beats it on the held-out test (85.2 % vs 77.8 %).
3. **Most wrong answers are SQL mistakes, not missing tables.** With hints, 172 of the app's 223
   wrong answers (77 %) ran with every gold table in the prompt. Without hints, 236 of 337 (70 %).
4. **The app refuses a little more** (2.6 % vs 1.0 % with hints). 11 of its 13 refusals were
   questions where a needed table had been dropped, so the SQL writer correctly said it could not
   answer.
5. **Lenient is about 5 points above strict.** Those answers have the right rows plus extra
   columns, which BIRD's metric counts as wrong.

## Fixes since the first run

- **Join hints used the wrong key.** The join graph wrote every join as `child.col = parent.id`,
  Odoo's convention. 67 of the 87 foreign keys in these databases point at another column
  (`satscores.cds = schools.cdscode`), so the app told the model to join on columns that do not
  exist. Only the app uses join hints. Fixed, the app gains 3.2 points with hints (paired against
  the first run: 31 questions newly right, 15 newly wrong, p = 0.026). The whole schema moves
  1.9 points (28 vs 19, p = 0.24), within run-to-run noise.
- **Mixed-case and spaced column names** (`"School Name"`, three databases) are now shown quoted.
  The SQL prompt gained two rules for JSON columns and quoted names (version 3); neither applies
  much to BIRD. Both changes came from the LiveSQLBench run (`livesqlbench-large-e2e.md`).

## What it does not show

- It does not test the part this system is built for: picking 10–20 tables out of hundreds. BIRD's
  databases are too small. LiveSQLBench-large (about 54 tables per database) does:
  `livesqlbench-large-e2e.md`.
- One run per setup. On `own-erp`, the spread between runs was about ±1–2 points.
- No gold-label audit yet. BIRD is known to have some wrong gold SQL, and it affects both setups
  equally.

## Possible change (not made)

When the whole schema fits the prompt budget, skip table selection. This would close the gap on
BIRD and changes nothing on Odoo. It is a general rule, not a BIRD-specific tweak, but it would
need its own row in the ablation.
