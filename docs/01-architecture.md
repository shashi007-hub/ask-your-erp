# 01 — Architecture

## 1. The idea in one paragraph

We never search the ERP's *data*. We search a *description of the data*: one "schema card" per table and
important column, plus business rules (glossary) and verified example queries. A question retrieves a small,
relevant slice of the schema; a join graph adds the tables needed to connect that slice; an LLM writes SQL
against only that slice; plain code validates it; Postgres runs it read-only; an LLM summarises the rows.
Models suggest. Code decides what is allowed to run.

## 2. System context

```mermaid
flowchart LR
  user([Business user]) -->|browser| fe[Angular app]
  fe -->|REST + SSE, cookie session| be[FastAPI backend]
  be -->|read-only SQL| erp[(Odoo PostgreSQL<br/>demo company)]
  be -->|users, history, llm_calls,<br/>cards + vectors| app[(App PostgreSQL<br/>+ pgvector)]
  be -->|chat completions| sarvam[[Sarvam serverless models]]
  be -->|in-process| local[[Local models<br/>bge-m3 embeddings<br/>bge reranker]]
```

Two databases on purpose: the ERP database is only ever read; everything the app writes lives in its own database.

## 3. Offline: building the index (runs once, then on schema change)

```mermaid
flowchart LR
  erp[(Odoo DB)] --> intro[Introspect<br/>tables, columns, FKs,<br/>bounded sample values]
  intro --> cards[Card builder<br/>one card per table<br/>and key column]
  cards --> desc[Describer<br/>LLM writes missing<br/>descriptions, cached]
  ovr[config/overrides.yaml<br/>hand-written fixes] --> desc
  gloss[config/glossary.yaml<br/>rules + examples] --> embed
  desc --> embed[Embed with bge-m3]
  embed --> idx[(schema_cards table<br/>vector + tsvector)]
  intro --> jg[Join graph builder<br/>FK edges minus audit cols]
  jg --> graph[(join_graph.json)]
```

**Schema card example** (what actually gets embedded):

```
TABLE stock_picking
A stock transfer: incoming receipt from a supplier, outgoing delivery to a customer, or internal move.
Columns: partner_id (supplier or customer, -> res_partner), scheduled_date (expected date),
date_done (actual completion), state (draft|waiting|assigned|done|cancel),
picking_type_id (-> stock_picking_type; code 'incoming' = receipt).
Related: stock_move, res_partner, stock_picking_type, purchase_order (via origin).
```

## 4. Online: answering one question

```mermaid
sequenceDiagram
  autonumber
  participant UI as Angular app
  participant API as FastAPI
  participant R as Retriever (dense + BM25)
  participant RR as Reranker
  participant JG as Join graph
  participant LLM as SQL model (Sarvam)
  participant V as Validator (sqlglot)
  participant DB as Odoo DB (read-only)
  participant M as Meter (llm_calls)

  UI->>API: POST /api/questions
  API-->>UI: 202 {question_id}
  UI->>API: GET /api/questions/{id}/events (SSE)
  API->>R: question text
  R-->>API: ~40 candidate cards
  API-->>UI: event stage=retrieving
  API->>RR: question + candidates
  RR-->>API: top tables (≤ 15) + scores
  API->>JG: kept tables
  JG-->>API: bridge tables + join conditions
  API->>R: glossary + example lookup
  API-->>UI: event retrieval {tables, scores}
  API->>LLM: prompt(question, schema slice, joins, rules, examples)
  LLM-->>M: usage (tokens) -> cost
  LLM-->>API: SQL
  API-->>UI: event sql
  API->>V: SQL
  V-->>API: ok | reject(reason)
  API->>DB: SELECT (timeout, row limit)
  DB-->>API: rows
  Note over API,LLM: on error / odd result: retry ≤ 2 with the error
  API->>LLM: summarise(question, sql, rows sample)
  API-->>UI: event result, event answer, event done
```

## 5. Backend components

```mermaid
flowchart TB
  subgraph api[api — FastAPI routers]
    auth_r[auth] --- q_r[questions] --- s_r[schema] --- u_r[usage] --- a_r[admin]
  end
  subgraph app_layer[application]
    qs[QuestionService] --> runner[PipelineRunner]
    us[UsageService]
    idx[IndexingService]
  end
  subgraph pipeline[pipeline steps]
    s1[RetrieveSchema] --> s2[Rerank] --> s3[ExpandJoins] --> s4[FetchRules] --> s5[GenerateSql] --> s6[ValidateSql] --> s7[Execute] --> s8[Summarize]
  end
  subgraph ports[ports — Protocols]
    P1[Embedder] ; P2[Reranker] ; P3[LLMClient] ; P4[CardStore] ; P5[SqlExecutor] ; P6[Repositories]
  end
  subgraph adapters
    A1[BgeM3Embedder] ; A2[BgeReranker / LlmReranker] ; A3[SarvamClient → MeteredLLMClient] ; A4[PgVectorCardStore] ; A5[PostgresReadOnlyExecutor] ; A6[SqlAlchemy repos]
  end
  api --> app_layer
  runner --> pipeline
  pipeline --> ports
  adapters -.implements.-> ports
```

## 6. App database (ER)

```mermaid
erDiagram
  USERS ||--o{ SESSIONS : has
  USERS ||--o{ QUESTIONS : asks
  QUESTIONS ||--o{ QUESTION_EVENTS : traces
  QUESTIONS ||--o{ LLM_CALLS : costs
  QUESTIONS ||--o| FEEDBACK : rated
  INDEX_JOBS ||--o{ LLM_CALLS : costs
  USERS {
    uuid id PK
    string username
    string password_hash
    timestamptz created_at
  }
  SESSIONS {
    uuid id PK
    uuid user_id FK
    timestamptz expires_at
    timestamptz revoked_at
  }
  QUESTIONS {
    uuid id PK
    uuid user_id FK
    text question
    string status
    text sql
    jsonb tables_used
    text answer
    int row_count
    int latency_ms
    text error
    timestamptz created_at
  }
  QUESTION_EVENTS {
    bigint id PK
    uuid question_id FK
    string type
    jsonb payload
    timestamptz at
  }
  LLM_CALLS {
    bigint id PK
    uuid question_id FK
    uuid index_job_id FK
    string step
    string model
    int prompt_tokens
    int completion_tokens
    bool tokens_estimated
    numeric cost_inr
    int latency_ms
    timestamptz at
  }
  FEEDBACK {
    uuid question_id PK
    int rating
    text comment
  }
  INDEX_JOBS {
    uuid id PK
    string status
    timestamptz started_at
    timestamptz finished_at
  }
  SCHEMA_CARDS {
    bigint id PK
    string kind
    string key
    text body
    vector embedding
    tsvector lexical
    string schema_hash
  }
```

`SCHEMA_CARDS.kind` is one of `table | column | glossary | example`.

## 7. Deployment (local)

```mermaid
flowchart LR
  subgraph compose[docker compose]
    fe[frontend<br/>ng serve :4200<br/>proxy /api -> backend]
    be[backend<br/>uvicorn :8000]
    odoo[odoo<br/>init with demo data]
    odb[(odoo-db<br/>postgres)]
    adb[(app-db<br/>postgres + pgvector)]
  end
  fe --> be --> odb
  be --> adb
  odoo --> odb
```

The Angular dev-server proxy puts frontend and API on one origin, so cookies and CSRF behave like production.

## 8. Key design decisions

| Decision | Why |
| --- | --- |
| Embed schema descriptions, not data rows | Tiny index, no sensitive data in embeddings, answers are computed not guessed |
| Two-stage retrieval (hybrid search → reranker) | Search is fast but rough; reranker is sharp but slow; together they are both |
| Join graph in NetworkX, no graph DB | A few hundred nodes; shortest paths in milliseconds |
| Validator + read-only role | Defence in depth: a bug in one does not cause harm |
| POST then SSE for progress | `EventSource` only supports GET; streaming makes 5–10 s waits feel fast |
| Every LLM call through a metering decorator | Cost visible per question, per step, per model; budget can stop spending |
