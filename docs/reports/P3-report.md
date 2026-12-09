## Phase P3 report — Joins, rules, UI

### What was built
- **Join graph** `indexing/join_graph.py`: FK edges without audit columns (`create_uid`, `write_uid`);
  cost model (ranked tables 1, header→line / `_rel` link tables 1.5, other tables 4, hub tables ×2,
  max path cost 6); Steiner approximation `connect()` plus `edges_between()` for direct links.
- **Pipeline `prepare` steps** (run after retrieval, `pipeline/runner.py`):
  `ConfidenceGate` (`steps/confidence_gate.py`), `ExpandJoins` (`steps/expand_joins.py`),
  `FetchRules` (`steps/fetch_rules.py`: glossary rules + example question/SQL pairs, and the tables they name).
- **Glossary** `config/glossary.yaml` (14 business rules, 8 worked examples, all checked against the ERP),
  loaded by `indexing/glossary.py`, indexed as `glossary` / `example` cards.
- **Fan-out check** `sql/fanout.py`: flags SUM/AVG/COUNT over a header table while its line table is
  joined in the same SELECT; reported in the answer's sanity findings (`steps/execute.py`).
- **Prompt sections** `llm/prompts/sql_context_{joins,rules,examples}.md` (versioned).
- **Pipelines** `config/pipelines/{joins,rules,examples,full,full_llmrerank}.yaml`; `app.yaml` = full_llmrerank.
- **UI**: History page (search, status badges, load more, `/` shortcut), question drawer (answer, SQL,
  tables, result, "Run again"), 👎 comment box, Spend projected month-end + index-job share.
- **API**: `QuestionDetail` gains `config`, `columns`, `rows`, `truncated`; usage gains `index_inr` and
  `budget.projected_inr` (`docs/openapi.yaml`, regenerated client).
- **Security**: `api/security_headers.py` (nosniff, DENY, no-referrer, COOP, API CSP); dev-server CSP in
  `angular.json`; login rate limit configurable (`LOGIN_ATTEMPTS_PER_MINUTE`, default 5).
- **Eval set** grown to 100 questions (70 dev / 30 test); q51 is the dedicated fan-out question.
- **Demo**: `docs/demo/ask-your-erp-demo.webm` (`make demo-video`), README rewritten.

### How to run
```
make up && make index      # glossary + examples are indexed with the tables
open http://localhost:4300 # Ask → History → Spend
make eval CONFIG=full_llmrerank RUNS=3 SPLIT=dev
```

### How to verify
- Ask "total value of confirmed sales orders that include Office Chair Black" → answer uses
  `EXISTS` (no double count); with a naive join the sanity panel shows a fan-out warning.
- History → open a question → "Run again" lands on Ask with the same question.
- `curl -sI localhost:8000/api/health` → `content-security-policy: default-src 'none'; frame-ancestors 'none'`.
- `make e2e` → 7 passed.

### Test results
Backend unit + security 180 passed, integration 20 passed, frontend 16 passed, e2e 7 passed (stub LLM),
`make lint` clean. DoD tests in `tests/unit/test_joins_fanout.py` (audit columns never used, Steiner
bridge through a line table, fan-out flagged on q51's naive SQL). `join_graph` 90 %, `fanout` 89 % coverage.

### Evaluation (own-erp dev, 70 q, 3 runs)
| Row | EX | Recall@5 | Complete set | Context tokens | ₹ / q | p50 s |
|---|---|---|---|---|---|---|
| hybrid_rerank (P2 base for rows 7–10) | 52.9 ± 0.8 | 69.5 | 69.0 | 4,809 | 0.028 | 17.9 |
| + joins | 54.6 ± 0.8 | 69.5 | 69.0 | 4,821 | 0.013 | 2.1 |
| + rules | 59.8 ± 0.8 | 69.5 | 84.5 | 5,562 | 0.018 | 2.2 |
| + examples | 75.9 ± 1.4 | 69.5 | 94.8 | 6,213 | 0.018 | 2.4 |
| full (+ fan-out check) | 77.0 ± 1.6 | 69.5 | 94.8 | 6,213 | 0.015 | 2.6 |
| **full_llmrerank (app)** | **77.0 ± 0.8** | **94.1** | 94.8 | **3,652** | 0.050 | 8.6 |
| full_schema (ceiling) | 74.7 ± 0.8 | n/a | 100 | 42,195 | 0.023 | 1.3 |

Retrieval + joins + rules + examples matches sending the whole schema with 1/11 of the context.
Caveats (cost depends on run order because of prompt caching; bge latency hidden by the score cache;
examples written in the same session as the eval set) are in `eval/results/ablation-notes.md`.

### Deviations from the plan and why
1. **Join cost model** instead of plain FK shortest paths: raw Odoo paths went through pricelists and
   fiscal positions. Joins add conditions but no gold tables (complete set unchanged).
2. **Confidence gate ships off** (`min_confidence: 0`): best scores do not separate answerable
   (median 0.034) from unanswerable (max 0.025); the SQL writer already refuses all 12 dev unanswerables.
3. **App reranker = LLM**, not bge: bge costs ~65 s CPU per question in Docker (Docker on macOS has no
   GPU; llama.cpp on the M4 GPU brings it to ~4 s, still slower than the LLM's ~1 s; eval-only adapter
   `RERANKER_URL` + `make reranker-gpu`).
4. **Example SQL also adds its tables** to the prompt — 6 of the 9 questions examples fixed were retrieval misses.
5. **Integration test pins `full_schema`** so it does not depend on index state.

### Open issues carried into P4
- **Lighthouse accessibility ≥ 90** (P3 DoD): not run — Lighthouse is a new dependency, needs approval.
  A manual audit (labels, alt text, landmarks, headings, `lang`) found no issues.
- `pip-audit` for Python dependencies needs approval; `npm audit`: 0 production vulnerabilities.
- SQL panel shows the model's SQL; the executed SQL adds `LIMIT 1001` — decide whether to show both.
- Latency re-measure on a quiet machine; cost at uncached prices; frozen test-split run.
- BIRD Mini-Dev end-to-end eval needs download approval.
