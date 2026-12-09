# P2 — Retrieval (weeks 5–6)

**Goal:** find the right tables and columns reliably while sending the SQL model a small schema slice.

## Inputs
- Odoo DB (read-only), P1 pipeline and eval harness
- Local models bge-m3 and bge-reranker-v2-m3; `describe_schema` model role

## Steps
1. **Introspection** (`indexing/introspect.py`): tables, columns, types, PK/FK, row estimates, bounded distinct samples for low-cardinality columns; skip free-text and personal-data columns.
2. **Card builder** (`indexing/card_builder.py`): table and column cards (template in `docs/01-architecture.md`).
3. **Describer** (`indexing/describer.py`): LLM descriptions for cards missing one, cached by schema hash; `config/overrides.yaml` wins over LLM text. Cost attributed to the index job.
4. **Indexer + store**: `schema_cards` table (pgvector + tsvector), `PgVectorCardStore`; admin endpoint `POST /admin/index/rebuild` + job status; `make index`.
5. **Retrieval strategies**: `retrieval/dense.py`, `lexical.py`, `fusion.py` (reciprocal rank fusion); configs `dense_cards`, `hybrid`.
6. **Rerankers**: `local_models/reranker.py` (bge) and `LlmReranker` (`rerank_llm` role); configs `hybrid_rerank`, `hybrid_llmrerank`; hard cap on kept tables.
7. **Why-tables data**: `retrieval` SSE event carries scores; Ask page drawer shows them.
8. **Schema explorer page**: `/schema` grid + detail drawer using `/schema/tables` endpoints.
9. **Schema-retrieval benchmark loader** and runs.

## Outputs
- `make index` builds cards + embeddings in minutes; schema explorer shows descriptions
- Ablation rows 3–5 on `own-erp` and `schema-retrieval`

## Definition of done
- [ ] Re-index skips unchanged tables (schema hash)
- [ ] Retrieval regression test (recall@10 on 50 frozen questions) in CI
- [ ] Complete-set rate and context size reported next to recall
- [ ] Phase report explains which strategy wins and why, with examples
