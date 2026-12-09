"""Ask -> SSE -> detail -> CSV over HTTP, against the live Odoo DB, with the stub LLM.

The SQL really runs as erp_reader; only the model replies are scripted. Run: make test-integration
"""

import json
import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from erp_ask.container import build_container
from erp_ask.llm.stub import StubLLMClient
from erp_ask.main import create_app
from erp_ask.settings import Settings
from tests.fakes import FakeClock, HashEmbedder, memory_repositories

pytestmark = pytest.mark.integration
PASSWORD = "demo-password"
SQL = (
    "```sql\nSELECT name, customer_rank FROM res_partner\n"
    "WHERE customer_rank > 0 ORDER BY name\n```"
)


@pytest.fixture
def client() -> Iterator[TestClient]:
    settings = Settings(
        demo_password=SecretStr(PASSWORD),
        erp_db_host="localhost",
        erp_db_port=5433,
        app_database_url=SecretStr("postgresql+psycopg://app:app@localhost:1/app"),
        llm_provider="stub",
        default_pipeline="full_schema",  # ERP execution is under test here, not retrieval
    )
    stub = StubLLMClient()
    stub.add_rule("generate_sql", "customers", SQL)
    stub.add_rule("summarize", "customers", '{"summary": "Here they are.", "assumptions": []}')
    container = build_container(
        settings, memory_repositories(), FakeClock(), llm_provider=stub, embedder=HashEmbedder()
    )
    with TestClient(create_app(settings, container)) as c:
        deadline = time.monotonic() + 30
        while not container.questions.schema.ready and time.monotonic() < deadline:
            time.sleep(0.05)
        login = c.post("/api/auth/login", json={"username": "demo", "password": PASSWORD})
        assert login.status_code == 200
        c.headers["X-CSRF-Token"] = c.cookies["csrf_token"]
        yield c


def read_events(client: TestClient, question_id: str) -> list[tuple[str, dict[str, object]]]:
    events: list[tuple[str, dict[str, object]]] = []
    with client.stream("GET", f"/api/questions/{question_id}/events") as res:
        kind = ""
        for line in res.iter_lines():
            if line.startswith("event: "):
                kind = line.removeprefix("event: ")
            elif line.startswith("data: "):
                events.append((kind, json.loads(line.removeprefix("data: "))))
                if kind == "done":
                    break
    return events


def test_ask_streams_progress_then_stores_the_answer(client: TestClient) -> None:
    res = client.post("/api/questions", json={"question": "Which customers do we have?"})
    assert res.status_code == 202
    qid = res.json()["question_id"]

    events = read_events(client, qid)
    kinds = [k for k, _ in events]
    assert kinds[0] == "stage" and kinds[-1] == "done"
    assert events[-1][1]["status"] == "answered"
    result = next(data for kind, data in events if kind == "result")
    assert isinstance(result["row_count"], int) and result["row_count"] > 0

    detail = client.get(f"/api/questions/{qid}").json()
    assert detail["status"] == "answered" and detail["answer"] == "Here they are."
    assert "LIMIT" in detail["sql"]
    csv_text = client.get(f"/api/questions/{qid}/result.csv").text
    assert csv_text.splitlines()[0] == "name,customer_rank"

    replay = read_events(client, qid)  # late subscriber gets the stored events
    assert [k for k, _ in replay] == kinds
