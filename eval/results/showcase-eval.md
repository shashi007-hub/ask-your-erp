# Showcase questions: live run (2026-12-09)

Source: `frontend/src/app/features/ask/showcase/showcase-questions.json` (also drives the home page).
Run through the real API with the app pipeline (`full_llmrerank`, Sarvam), one run per question; judged by
reading the SQL and answers against the Odoo demo data. Not a scored benchmark.

## Finding
The first wording of the persona questions was vague ("nobody's followed up", "since Friday", "underperforming",
"pay late"). The generator answers `CANNOT_ANSWER` when a word has no obvious column or when it has no date anchor,
so 4 of them were refused and several others only half-worked. Rewording each to name the status, the date window or
the metric made all 18 persona questions answer, with SQL checked by hand.

Known limit still true for vague input: `generate_sql.md` does not say `CURRENT_DATE`/`NOW()` are allowed
and `CANNOT_ANSWER` is used readily, so a vague question can be refused. The "Ambiguous questions" and
"messy input" groups on the home page show this on purpose.

## Result (after rewording)
- 18/18 persona questions answered. Empty results (0 rows) are real: no quote above 10000, no stale stock
  in the last 90 days, no invoice whose total differs from untaxed + tax.
- Edge cases behave as intended: write/DDL/injection requests refused, weather and HR refused, unknown customer
  and >$10M return an empty answer, typos and Hindi answer, "sales" and vague month/Europe questions ask for detail.
- Caveats: the password-hash refusal is because the column is not in the schema cards, not a dedicated rule
  (the read-only role and validator are the real protection). A few refusals took 17 to 33 s (LLM retries).
