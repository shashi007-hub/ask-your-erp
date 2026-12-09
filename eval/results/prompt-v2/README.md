# Prompt v2 — "filter only what the question asks for" (dev split, 3 runs)

Change (`llm/prompts/generate_sql.md` v1 → v2): the v1 line "Cancelled or draft documents usually
should not count: check state columns" was replaced by: add a state/active filter only when the
question's words call for it or a business rule defines a term the question uses; when the question
states the condition, follow its wording exactly. Derived from `../failure-analysis.md` (dev only).

| Config | EX v1 | EX v2 | Fixed | Newly broken |
|---|---|---|---|---|
| `full_llmrerank` (app) | 77.0 ± 0.8 | **85.6 ± 0.8** | q05, q10, q19, q37, q93 | none |
| `full_schema` | 74.7 ± 0.8 | 81.0 ± 1.4 | 9 questions | q22, q77, q79 |

Correct refusal stays 100 % in both. The gap between app and full schema is about the same (+4.6),
so the fix helps the SQL writer, not retrieval.

Still failing (app, v2): q11, q84 (needed table not retrieved → refusal), q67, q89 (wrong source
table), q57 (untaxed vs total, month as text), q69, q94 (extra filter), q73, q80 (glossary
"waiting" states beat the literal "not done"). q73/q80/q94 point at glossary wording (transfers,
archived_records), which is the next change to try.

The held-out test split was run once with v1 (`../test-split/`). Any v2 test run is a second look
at the test set and is reported as such.
