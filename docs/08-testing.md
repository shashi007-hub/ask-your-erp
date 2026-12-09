# 08 — Testing

Deterministic code gets ordinary tests. Anything an LLM touches is tested with recorded responses, golden
questions compared by **result set**, and the eval harness — never by asserting exact model text.

```mermaid
flowchart TB
  e2e[E2E: Playwright, stub LLM — few, slow] --> integ[Integration: pipeline vs Odoo DB in Docker]
  integ --> unit[Unit: pure functions, validators, fusion, graph, auth — many, fast]
  sec[Security suite: validator + read-only role + prompt injection] -.gate.-> integ
  evalh[Eval harness: benchmarks — nightly/manual] -.metrics.-> integ
```

| Layer | Scope | Tools | When |
| --- | --- | --- | --- |
| Unit (backend) | introspection parsing, card builder, BM25/RRF maths, join paths, validator, pricing, auth | pytest | every commit |
| Security | ~100 malicious + benign SQL strings (must be 100 %); read-only role cannot write/DDL; deny-listed functions; prompt-injection questions and planted DB values | pytest | every PR, blocks merge |
| LLM-dependent units | prompt assembly, retry/escalation logic, metering, summariser formatting | pytest + recorded cassettes (`tests/cassettes/`) | every commit |
| Integration | full pipeline against Odoo DB (testcontainers or compose) with stub LLM; 10 golden questions by result set | pytest | every PR |
| Retrieval regression | table recall@10 on 50 frozen questions must not drop > 2 points | eval harness, no LLM | every PR |
| API | auth flows, CSRF, 401/403/402 mapping, SSE replay | pytest + httpx | every commit |
| Frontend unit | stores, guards, interceptors, event-stream, data-table, bar-chart | Angular CLI runner | every commit |
| E2E | login → ask → see table + SQL → spend pill updates → logout | Playwright vs compose, `LLM_PROVIDER=stub` | PR smoke, nightly full |

## Fixtures

- `tests/fixtures/mini_erp.sql`: ~12-table schema mimicking Odoo purchasing/stock/accounting for fast unit tests.
- A frozen Odoo demo DB dump for integration tests (relative dates avoided in golden questions).
- Stub LLM: maps prompt hash → canned response; unknown prompts return a clear error so tests fail loudly.

## Coverage targets

≥ 80 % line coverage on non-LLM backend modules; validator and auth 100 % branch coverage.
