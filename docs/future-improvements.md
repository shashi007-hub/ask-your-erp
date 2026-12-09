# Future improvements (noted, not planned)

## Column meaning in the SQL prompt
The SQL writer picks columns that exist (no invalid-column retries in the v2 dev run) but sometimes
picks the wrong *meaning*: q89 sums `account_move_line.balance` (debit − credit, nets to ~0 per entry)
instead of `account_move.amount_total`; q10/q57 use `amount_untaxed` where "total" meant
`amount_total`; q67 uses `product_supplierinfo` (vendor price lists) instead of purchase lines.
The SQL prompt shows column names and types only.
- Add short column notes for key columns (Odoo help text + glossary) to the SQL prompt.
- Glossary: say which total "sales"/"revenue" means by default.

## Search cards: column ranking
Cards list at most 25 columns (`MAX_CARD_COLUMNS`), references first, so tables with many links
lose business columns: the `account_move` card has no `amount_total`, `invoice_date_due` or
`move_type`. Rank amounts, dates and type/state columns ahead of technical links (no LLM cost,
re-embed only). Affects table search only; the SQL writer always gets every column.

## Glossary wording
q73/q80 (`transfers` rule's "waiting" states beat the literal "not done or cancelled") and q94
(`archived_records` "usually excluded") — reword so the question's literal condition wins.

## Retrieval: top-up and adaptive cut-off
The app sends only the LLM reranker's picks (3–4 tables). On the external benchmarks, topping them
up with the hybrid ranking to 10 tables raised recall@10 from 0.78 to 0.91 (LiveSQLBench-large) and
0.66 to 0.81 (BEAVER), at no extra LLM cost (`eval/results/retrieval-summary.md`).
- Top up the picks in the app and check q11 / q84 (refused: needed table not retrieved) on Odoo.
- Let the cut-off grow with the question (BEAVER questions needing 7+ tables: recall@10 0.38).
- On narrow schemas a bigger cut without a reranker may be cheaper for the same recall
  (`eval/results/beaver-cost.md`); needs an answer-accuracy run to decide.
