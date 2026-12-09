# How to read `ablation.md` (own-erp, dev split, P3)

Suite: `eval/data/own_erp.jsonl`, **dev split**: 70 questions (58 answerable, 12 unanswerable),
3 runs per row. The 30 test questions stay unseen until P4's single final run.

- **EX**: share of the 58 answerable questions whose result set matches the gold (unanswerable ones are scored separately as "Correct refusal").
- **Recall@k / Complete set**: gold tables among the first k ranked tables / all gold tables in the
  prompt (after join and rule expansion). `full_schema` sends every table, so recall is n/a.
- **Context tokens**: average prompt size sent to the SQL writer.

## Caveats

1. **`restrict_tables` is on in every row.** The validator rejects tables the model was not shown.
   In P1 it was off, and `dense_names` scored 51.7 % partly because the model wrote SQL against Odoo
   tables it knew from pretraining. With the guard it scores 13.8 %, which is the honest retrieval number.
2. **₹ / question depends on run order.** Sarvam caches prompt prefixes; rows run later reuse
   prefixes from earlier rows and runs (e.g. 4,185 of 4,411 prompt tokens cached in `joins`, against
   2,988 in `hybrid_rerank`). Compare cost across rows only with that in mind; P4 reports cost at
   uncached prices as well.
3. **bge latency is hidden by the score cache.** The eval cached cross-encoder scores
   (`RERANK_CACHE`), so only `hybrid_rerank` run 1 paid the full cost of about 65 s of CPU per question.
   Later bge rows show the pipeline without that cost. The app uses the LLM reranker for this reason.
4. **`full_llmrerank` latency was measured while another CPU job ran** (gate calibration); P4
   re-measures it on a quiet machine.
5. **Examples (row 9, +16 points)**: 6 of the 9 questions it fixed were *retrieval misses*. The
   examples' SQL names `res_partner` / `product_product` / `product_template`, and `FetchRules` adds
   those tables to the prompt. Two gains (q51, q05) share a pattern with an example (`EXISTS` for
   header totals, salesperson name via `res_users.partner_id`). No example repeats an eval question,
   but they were written by the same person in the same session as the eval set: treat row 9 as
   optimistic until the P4 test split confirms it.
6. **Join expansion (row 7)** adds join conditions, but no missing gold tables (complete set
   unchanged at 69.0 %). Odoo's FK graph is dense with incidental links (pricelists, fiscal
   positions), so paths are limited to ranked tables plus their line and `_rel` tables, and paths
   outside that set are dropped rather than guessed.
7. **Confidence gate**: the best bge score does not separate answerable (median 0.034) from
   unanswerable questions (max 0.025). Any threshold that catches the unanswerable ones refuses many
   answerable ones, and the SQL writer already refuses all of them correctly. The gate ships off
   (`min_confidence: 0`).
