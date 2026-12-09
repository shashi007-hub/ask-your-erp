# 06 — Models and costs

## 1. Which model does what

All chat models are **Sarvam serverless** (OpenAI-compatible, base URL `https://api.sarvam.ai/v2`).
Embeddings and reranking run **locally** because Sarvam's embedding model needs provisioned throughput and
Sarvam has no rerank endpoint.

| Role (`step`) | Default model | Why | Fallback / comparison |
| --- | --- | --- | --- |
| `generate_sql` | `deepseekv4.1-flash-1017` | Strong at code, 1M context, cheap (₹14 in / ₹55 out per 1M, introductory) | `glm5.3` for hard questions or retries; `sarvam-105b` as a cheap comparison |
| `generate_sql_escalation` | `glm5.3` | Bigger reasoning model, used only on 2nd retry or "hard" questions | DeepSeek Pro if provisioned access is available |
| `describe_schema` (offline) | `glm5.3-flash` | Bulk, simple writing, cheapest per output token | `sarvam-105b` |
| `summarize` | `glm5.3-flash` | Short text from rows | — |
| `rerank_llm` (ablation only) | `glm5.3-flash` | Compare LLM-as-reranker vs local bge | — |
| embeddings | local `BAAI/bge-m3` (1024-dim) | Free, multilingual (German later) | — |
| reranker | local `BAAI/bge-reranker-v2-m3` | Free, CPU-OK for ~40 pairs | `rerank_llm` |

Models are referenced by **role** in code; `config/models.yaml` maps role → model ID, so swapping a model is a
config change and an eval run, not a code change.

**Reasoning tokens.** These models think before answering; those tokens count against `max_tokens` and are
billed as output. `glm5.3` / `glm5.3-flash` cannot turn reasoning off, DeepSeek V4.1 Flash can. So every role
in `models.yaml` sets `reasoning_effort` (`none` for `generate_sql` as the P1 baseline, `low` elsewhere) and a
`max_tokens` cap large enough that reasoning cannot eat the whole answer (a cap is not a charge).

## 2. Prices (₹ per 1M tokens, Sarvam Token Factory page, checked 2026-12-07)

| Model | Input | Output | Note |
| --- | --- | --- | --- |
| `sarvam-105b` | 10 | 25 | introductory until end of 2026 |
| `glm5.3` | 126 | 390 | |
| `glm5.3-flash` | 13.5 | 45 | |
| `gemma4` | 35 | 90 | |
| `deepseekv4.1-flash-1017` | 14 | 55 | introductory until end of 2026 |
| `qwen38-27b` | 18 | 230 | |

**Introductory prices end at the end of 2026.** `config/pricing.yaml` stores prices with `valid_from` dates so
old calls keep their historical price and new calls use the new one. Update it in January.

## 3. How every call is metered

```mermaid
flowchart LR
  step[Pipeline step] --> m[MeteredLLMClient]
  m -->|budget check| b{Budget left?}
  b -- no --> err[BudgetExceededError -> 402]
  b -- yes --> c[CachingLLMClient] --> r[RetryingLLMClient] --> s[SarvamClient]
  s --> resp[response + usage?]
  resp --> m
  m --> price[PriceBook: tokens x price at call time]
  price --> db[(llm_calls row)]
```

- Decorator order: metering outermost (records cache hits as ₹0 with `cached=true`), then cache, then retry.
- **Token counts:** use the provider's `usage` object if present (Sarvam does report it — see the spike
  result below). If missing, estimate at ~4 characters per token (`llm/tokens.py`) and store
  `tokens_estimated = true`; the UI shows "≈" for estimated amounts.
- **Cost** = (prompt − cached) × input + cached × cached_input + completion × output, at the price valid on the
  call's date. `completion_tokens` already includes reasoning tokens.
- Each row stores: step, model, prompt version, question/job id, prompt / completion / cached / reasoning
  tokens, estimated flag, cost, latency, cached flag.

### Spike result (P0, 2026-12-07) — `make spike-usage`

Each configured model was called once through `MeteredLLMClient` with the `ping` prompt
(`POST https://api.sarvam.ai/v2/chat/completions`, header `api-subscription-key`).

| Model | usage returned | prompt | completion | cached | reasoning | estimated | cost ₹ |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `deepseekv4.1-flash-1017` (`reasoning_effort: none`) | yes | 23 | 2 | 0 | 0 | false | 0.000432 |
| `glm5.3` (`low`) | yes | 31 | 3 | 0 | 0 | false | 0.005076 |
| `glm5.3-flash` (`low`) | yes | 31 | 11 | 0 | 9 | false | 0.000914 |

Findings:
- Sarvam returns an OpenAI-style `usage` with `prompt_tokens_details.cached_tokens` and
  `completion_tokens_details.reasoning_tokens`, so costs are exact; the estimate is only a fallback.
- `glm5.3-flash` spends reasoning tokens even at `low` on a one-word reply — hence the larger `max_tokens`.
- Errors: 402 = credits exhausted (not retried), 403 = bad key, 429/502/503 = retried with backoff.
  Pay-as-you-go limit for these models: 50 requests/minute.

## 4. Budget

- `MONTHLY_BUDGET_INR` (editable on the Spend page). `HARD_STOP_AT_BUDGET=true` blocks new LLM calls at 100 %
  (API returns 402 `budget_exceeded`); otherwise it only warns.
- Spend pill: amber ≥ 80 %, red ≥ 100 %.
- Eval runs show an up-front estimate (questions × avg cost per question from recent runs) and ask to confirm.

## 5. Expense tracker page (what the user sees)

| Widget | Data |
| --- | --- |
| KPI tiles | Spend today, this month, average per answered question, calls this month |
| Budget meter | Used vs monthly budget, projected month-end at current daily rate |
| Daily spend bars | Last 30 days, hover shows calls and ₹ |
| By model | Table: calls, tokens in/out, ₹, share of total |
| By pipeline step | Which step costs most (usually `generate_sql`), avg latency |
| Recent calls | Paginated table with filters (model, step), link to the question |
| Index job costs | Offline description generation shown separately from question costs |

## 6. Rough cost expectations (to validate in P1)

A question sends ~3–6k prompt tokens (schema slice + rules + examples) and gets ~300 tokens of SQL, plus a
summary call of ~1.5k in / ~150 out. At the default models that is roughly **₹0.1–0.2 per question**.
Describing ~300 tables once is roughly **₹10–30**. Treat these as estimates until P1 measures real numbers.
