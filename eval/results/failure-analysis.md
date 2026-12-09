# Failure analysis — app pipeline (`full_llmrerank`), own-erp dev split

Source: `own-erp__full_llmrerank__20261208T044021Z.json` (70 questions × 3 runs = 210 answers,
40 wrong). The 40 wrong answers come from **14 questions**: 13 fail in every run, q37 fails once.
Gold SQL vs the model's SQL was compared by hand for each one. The scorer allows extra columns,
so none of these fail on extra columns alone.

## Where the failures come from

| Cause | Questions | Also fails with `full_schema`? |
|---|---|---|
| **A. Adds a filter the question did not ask for** | q05, q19, q37, q69, q93, q94 | 5 of 6 (not q93) |
| **B. Glossary default overrides the literal wording** | q73, q80 | q73 yes |
| **C. Ambiguous amount (untaxed vs total) / output format** | q10, q57 | q57 yes |
| **D. Wrong source of truth** | q67, q89 | both yes |
| **E. Refuses an answerable question (needed table not in context)** | q11, q84 | no |

**9 of the 14 questions also fail when the model sees the whole schema.** Most remaining errors
belong to the SQL writer and to question ambiguity, not to retrieval. Only E (2 questions, 6 of
210 answers) is a retrieval miss.

### A. Over-filtering (6)
The model adds "sensible" business filters the question doesn't ask for:
- q05 "How many sales orders does each salesperson have?" → adds `state = 'sale'`.
- q19 "average amount of a purchase order" → `state IN ('purchase','done')`; gold excludes only `cancel`.
- q37 "journal entries in each journal" → adds `state = 'posted'` (1 run of 3).
- q69 "vendors tagged 'Desk Manufacturers'" → adds `supplier_rank > 0`.
- q93 "different vendors we created purchase orders for" → adds a confirmed-state filter.
- q94 "storable versus not" → adds `active = TRUE`.

Some of these are defensible readings (is a quotation a "sales order"?). The gold follows the
literal question. The glossary makes this worse: it explains confirmed/archived states, and the
model applies them by default.

### B. Rule beats wording (2)
q73 "still not received" and q80 "neither done nor cancelled" both mean `state NOT IN
('done','cancel')`. The model used the glossary's "waiting to be processed" list
(`confirmed, waiting, assigned`), which leaves out `draft`.

### C. Ambiguity (2)
q10 "total of confirmed sales per customer country" and q57 "confirmed sales per month": the model
uses `amount_untaxed` (the revenue rule mentions it first); the gold uses `amount_total`. q57 also
formats the month as text `'2026-01'`, where the gold returns a date.

### D. Wrong source (2)
- q67 "products we have **bought** from more than one vendor" → uses `product_supplierinfo` (vendor
  price lists) instead of purchase order lines.
- q89 "total amount posted per journal" → sums `account_move_line.balance`, which nets to ~0 per
  entry, instead of `account_move.amount_total`.

### E. Retrieval → refusal (2)
- q11 "largest confirmed order and for which customer": `res_partner` was missing (recall 0.5);
  the model refused instead of answering without the customer.
- q84 "total debit per account type": `account_account` was missing (recall 0.67).

## What would fix it (ordered by expected gain on dev)
1. **Prompt: "apply only the filters the question asks for; when the question's wording is explicit,
   it wins over a glossary default"** — targets A + B (8 questions). Risk: hurts questions where an
   implied filter is correct (e.g. "revenue" should mean confirmed orders).
2. **Glossary wording**: revenue rule says which total to use for "sales"; transfers rule gives the
   `NOT IN ('done','cancel')` form for "not done" (C + B).
3. **Always keep `res_partner` when the question says customer/vendor** (E, q11). The `customer` rule
   should already bridge it; check why `FetchRules` did not add it.
4. D needs better table cards (`product_supplierinfo` = "vendor price list, not purchases";
   `account_move_line.balance` = "debit − credit, sums to 0 per entry").

These fixes come from the dev split only. The test-split numbers in the P4 report were produced
before any of them, with the config as frozen at the end of P3.
