# Held-out test split — one run per final config (P4)

The 30 test questions (27 answerable, 3 unanswerable) were never used while building or tuning.
Each config ran **once**, on 2026-12-08, with the config as frozen at the end of P3, before any
change suggested by `../failure-analysis.md`.

| Config | EX (answerable) | Correct refusal | Recall@5 | Complete set | Context tokens | ₹ / q | p50 s* |
|---|---|---|---|---|---|---|---|
| `full_schema` (ceiling: every table) | 77.8 % (21/27) | 3/3 | n/a | 100 % | 42,195 | 0.039 | 2.8 |
| `hybrid_llmrerank` (retrieval only) | 44.4 % (12/27) | 3/3 | 84.0 % | 63.0 % | 1,059 | 0.036 | 7.7 |
| `full` (bge reranker) | 85.2 % (23/27) | 3/3 | 59.9 % | 88.9 % | 6,251 | 0.115 | 14.9 |
| **`full_llmrerank` (app)** | **85.2 % (23/27)** | 3/3 | **94.4 %** | 96.3 % | **3,764** | 0.076 | 13.2 |

Reading it:
- The app pipeline beats sending the whole schema on unseen questions (85.2 % vs 77.8 %, i.e. 2 more
  questions right out of 27) with 1/11 of the context. With 27 questions, one question is 3.7 points:
  treat the gap as "at least as good", not as a precise margin.
- The dev result (77.0 %) was not inflated by the hand-written examples: test is higher, not lower.
- Retrieval alone (44 %) is not enough; rules + examples carry most of the gain, as on dev.
- \* **Latency and ₹ are not clean here**: the external schema benchmark ran in the same container at
  the same time (CPU contention), and test questions had no warm prompt cache. Clean latency and
  uncached cost are measured separately in the P4 report.

## Second look: prompt v2 (disclosed)

After the dev-only failure analysis, the SQL prompt changed (v2: "filter only what the question asks
for", see `../prompt-v2/README.md`). The app config was then run **once more** on the test split, as a
second look; the result is in `prompt-v2/`, kept apart from the frozen first run above.

| Config | EX (answerable) | Correct refusal | Still wrong |
|---|---|---|---|
| `full_llmrerank` + prompt v1 (frozen, above) | 85.2 % (23/27) | 3/3 | q27, q58, q72, q88 |
| `full_llmrerank` + prompt v2 (second look) | **92.6 % (25/27)** | 3/3 | q27, q88 |

The change was chosen on dev only, and it fixed 2 test questions without breaking any. Being a
second look at the same 27 questions, treat 92.6 % as an upper estimate; 85.2 % is the blind number.
