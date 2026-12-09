# 03 — Backend design

Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 + psycopg 3 · Alembic · sqlglot · NetworkX ·
sentence-transformers (bge-m3, bge-reranker) · httpx · structlog · pytest.

## 1. Package layout

```
backend/
  pyproject.toml
  alembic/                      # app DB migrations only (never the ERP DB)
  src/erp_ask/
    main.py                     # create_app(): routers, middleware, lifespan
    settings.py                 # pydantic-settings, reads .env
    container.py                # builds the object graph from settings (factory)
    api/
      deps.py                   # FastAPI Depends: current_user, services, csrf
      errors.py                 # domain exception -> HTTP response mapping (one place)
      sse.py                    # helpers to format SSE events
      routers/ auth.py questions.py schema.py usage.py admin.py health.py
      schemas/ auth.py questions.py usage.py schema.py common.py   # Pydantic DTOs
    domain/
      models.py                 # frozen dataclasses: Card, TableRef, JoinEdge, SqlQuery, ResultSet, Answer
      errors.py                 # DomainError, UnsafeSqlError, BudgetExceededError, ...
      ports.py                  # Protocols: Embedder, Reranker, LLMClient, CardStore, SqlExecutor, Clock
    pipeline/
      context.py                # QuestionContext: everything steps read/write
      step.py                   # Step Protocol + StepResult
      runner.py                 # runs steps, emits events, handles retries
      steps/ retrieve.py rerank.py expand_joins.py fetch_rules.py
             generate_sql.py validate_sql.py execute.py summarize.py
    retrieval/
      dense.py lexical.py fusion.py           # strategies + reciprocal rank fusion
    indexing/
      introspect.py card_builder.py describer.py join_graph.py indexer.py
    sql/
      validator.py executor.py sanity.py
    llm/
      client.py                 # LLMClient protocol re-export + ChatRequest/ChatResponse
      sarvam.py                 # adapter: OpenAI-compatible HTTP via httpx
      stub.py                   # deterministic provider for tests/e2e
      metered.py                # decorator: prices + stores every call, enforces budget
      pricing.py                # loads config/pricing.yaml, computes INR
      tokens.py                 # fallback token estimate when provider omits usage
      prompts/  generate_sql.md describe_table.md summarize.md rerank.md
      prompt_loader.py
    local_models/
      embedder.py reranker.py
    auth/
      passwords.py tokens.py csrf.py service.py
    persistence/
      db.py tables.py
      repositories/ users.py sessions.py questions.py llm_calls.py cards.py
    services/
      questions.py usage.py indexing.py
    eval/
      cli.py suites/ metrics.py normalize.py report.py
  tests/
    unit/ integration/ security/ fixtures/ cassettes/
```

Rule of thumb: if a file passes ~150 lines, it is doing two things. Split it.

## 2. Patterns we use (and where)

| Pattern | Where | Why |
| --- | --- | --- |
| **Ports & adapters** | `domain/ports.py` ↔ `llm/`, `local_models/`, `persistence/`, `sql/executor.py` | Swap Sarvam ↔ stub, bge ↔ LLM reranker without touching pipeline code |
| **Pipeline (chain of steps)** | `pipeline/` | Each step small and testable; ablations = turning steps on/off |
| **Strategy** | retrieval (dense, lexical, hybrid), rerankers | Config picks the strategy; eval compares them |
| **Decorator** | `MeteredLLMClient`, `CachingLLMClient`, `RetryingLLMClient` | Metering, caching and retries without changing callers |
| **Repository** | `persistence/repositories/` | SQL lives in one place; services talk in domain objects |
| **Factory / composition root** | `container.py` | All wiring in one file; tests build a container with fakes |
| **Value objects** | `domain/models.py` frozen dataclasses | Immutable data moving through steps |
| **Single error mapping** | `api/errors.py` | Domain raises meaningful errors; HTTP mapping in one place |

Not used on purpose: deep inheritance trees, service locators, metaclasses, global singletons.

## 3. Core interfaces

```python
# domain/ports.py
from typing import Protocol, Sequence
from .models import Card, ScoredCard, ResultSet, ChatRequest, ChatResponse

class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...

class Reranker(Protocol):
    def rerank(self, query: str, cards: Sequence[ScoredCard], top_k: int) -> list[ScoredCard]: ...

class CardStore(Protocol):
    def search_dense(self, vector: list[float], kinds: set[str], k: int) -> list[ScoredCard]: ...
    def search_lexical(self, query: str, kinds: set[str], k: int) -> list[ScoredCard]: ...

class LLMClient(Protocol):
    async def chat(self, request: ChatRequest) -> ChatResponse: ...

class SqlExecutor(Protocol):
    async def run(self, sql: str) -> ResultSet: ...
```

## 4. Pipeline

```python
# pipeline/step.py
class Step(Protocol):
    name: str
    async def run(self, ctx: QuestionContext) -> None: ...   # reads/writes ctx, may raise DomainError

# pipeline/runner.py (sketch)
class PipelineRunner:
    def __init__(self, steps: list[Step], emit: EventSink, max_sql_retries: int = 2) -> None: ...
    async def run(self, ctx: QuestionContext) -> Answer:
        for step in self._steps:
            await self._emit.stage(ctx.question_id, step.name)
            await step.run(ctx)
        return ctx.answer
```

`QuestionContext` is a small mutable dataclass holding: question, candidates, kept tables, join plan, rules,
examples, sql attempts, result, answer, and `step_settings` (which ablation toggles are on).
The retry loop for generate → validate → execute lives in one place (`runner.py`), not in steps.

The pipeline is **assembled from config** (`config/pipelines/*.yaml`) by the container, so an ablation row is
just a different config file, e.g.:

```yaml
# config/pipelines/full.yaml (row 9; see PipelineConfig in pipeline/config.py for every field)
retrieval: hybrid          # full_schema | dense_names | dense_cards | lexical | hybrid
reranker: bge              # none | bge | llm
candidates: 40
top_k: 15
restrict_tables: true      # validator only accepts the tables the model was shown
join_expansion: true       # P3: bridge tables + exact FK join conditions
rules: 3                   # P3: glossary rules in the prompt (0 = off)
examples: 2                # P3: verified examples in the prompt (0 = off)
fanout_check: true         # P3: header-total-after-line-join becomes a sanity retry
min_confidence: 0.0        # P3: refuse before SQL when the reranker's best score is lower
max_retries: 2             # self-correction; escalation model from config/models.yaml
```

As built, the runner has fixed slots (`retrieve`, `generate`, `validate`, `execute`, `summarize`) plus
`prepare`: steps that run after retrieval and before SQL is written — `ConfidenceGate`, `ExpandJoins`
(`indexing/join_graph.py`: FK graph without audit columns, Dijkstra paths, Steiner approximation) and
`FetchRules` (hybrid search over `glossary` / `example` cards built from `config/glossary.yaml`).
Tables that joins or rules need are added with reason `bridge`.

## 5. Metered LLM client (decorator)

```python
class MeteredLLMClient:
    def __init__(self, inner: LLMClient, pricing: PriceBook, calls: LlmCallRepository,
                 budget: BudgetGuard) -> None: ...

    async def chat(self, request: ChatRequest) -> ChatResponse:
        self._budget.ensure_available()                 # raises BudgetExceededError
        started = time.perf_counter()
        response = await self._inner.chat(request)
        usage = response.usage or estimate_usage(request, response)   # flags tokens_estimated
        cost = self._pricing.cost_inr(request.model, usage)
        await self._calls.add(LlmCall.from_(request, usage, cost, started))
        return response
```

`ChatRequest` carries `model`, `messages`, `step` (e.g. `generate_sql`), `question_id`/`index_job_id`.

## 6. SQL safety components

- `sql/validator.py` — `validate(sql: str, dialect: str) -> ValidatedSql`. Parse with sqlglot; exactly one
  statement; root is `Select`/`With`/`Union` of selects; reject any `Insert/Update/Delete/Merge/Create/Drop/
  Alter/Grant/Copy/Command`; reject function names on a deny-list (`pg_sleep`, `pg_read_file`, `dblink`,
  `lo_import`, `set_config`, ...); only tables from the allow-listed schemas; inject/limit `LIMIT ≤ ERP_MAX_ROWS`.
- `sql/executor.py` — connects as `erp_reader`, runs `SET LOCAL statement_timeout`, `SET TRANSACTION READ ONLY`,
  fetches at most `ERP_MAX_ROWS + 1` rows to detect truncation.
- `sql/sanity.py` — flags empty results, suspicious duplicates (fan-out), extreme values → triggers a retry hint.

## 7. Code rules

- Files ≤ 150 lines (hard 250). Functions ≤ 30 lines (hard 50). Max 4 parameters — otherwise a dataclass.
- `mypy --strict`, `ruff` (with `I`, `B`, `UP`, `SIM`, `RUF`). No `Any` in domain or pipeline.
- Async for I/O (DB, HTTP); CPU-bound model inference runs in a threadpool.
- No business logic in routers: routers parse, call one service method, map the result.
- Config via `Settings` injected through the container — never `os.environ` inside modules.
- Prompts are files with a `version:` front-matter line; the version is stored with every `llm_calls` row.
- Logs: structlog JSON with `request_id`, `question_id`, `step`. Never log rows, tokens or passwords.
