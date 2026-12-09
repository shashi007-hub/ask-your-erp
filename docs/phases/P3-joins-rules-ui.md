# P3 — Joins, business rules, product UI (weeks 7–9)

**Goal:** connect the chosen tables correctly, apply business rules, recover from errors — and make the app
feel finished.

## Inputs
- P2 index and retrieval; `config/glossary.yaml` (start from `glossary.example.yaml`)

## Steps
1. **Join graph** (`indexing/join_graph.py`): FK edges; drop audit columns (`create_uid`, `write_uid`, …); edge costs; inferred edges flagged; serialised to `join_graph.json`.
2. **ExpandJoins step**: shortest path for 2 tables, Steiner-tree approximation for 3+; prefer high-ranked tables; output bridge tables + exact join conditions for the prompt.
3. **Glossary + examples**: cards of kind `glossary` and `example`; `FetchRules` step; prompt includes matched rules and 1–3 examples.
4. **Self-correction**: runner feeds validation/execution/sanity errors back to `generate_sql`; escalation model on attempt 2; `retry` SSE events.
5. **Refusal**: low retrieval confidence or no matching rule for a key business term → "not in the ERP" or a stated assumption.
6. **History page**: list with search, status, cost, re-run; detail view.
7. **Spend page v2**: daily bars, by model, by step, projected month-end, index-job costs separate.
8. **Feedback bar** on answers (+1 / −1, comment).
9. **UX polish**: empty states, skeletons, keyboard shortcuts, dark mode audit, accessibility pass.
10. **Own ERP set to 100 questions**; ablation rows 6–9; BIRD Mini-Dev with/without evidence.

## Outputs
- Join-aware, rule-aware pipeline with retries; polished UI with history and full spend dashboard
- Ablation rows 6–9 on `own-erp`; first `bird-mini` numbers

## Definition of done
- [ ] Join paths never route through audit columns (test)
- [ ] Fan-out sanity check catches double counting on a dedicated test question
- [ ] E2E full suite green in stub mode
- [ ] Lighthouse accessibility ≥ 90 on Ask, History, Spend
