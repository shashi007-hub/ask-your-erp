from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from erp_ask.api.deps import get_health_service
from erp_ask.domain.errors import BudgetExceededError
from erp_ask.services.health import HealthReport


class FakeHealth:
    async def check(self) -> HealthReport:
        return HealthReport(erp_db=True, app_db=False, index=False, llm="stub")


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    app.dependency_overrides[get_health_service] = FakeHealth

    @app.get("/api/boom")
    async def boom() -> None:
        raise BudgetExceededError("Monthly LLM budget reached.")

    with TestClient(app) as c:
        yield c


def test_health_reports_each_dependency(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {
        "status": "degraded",
        "erp_db": True,
        "app_db": False,
        "index": False,
        "llm": "stub",
    }
    assert res.headers["x-request-id"]


def test_domain_error_maps_to_status_and_error_body(client: TestClient) -> None:
    res = client.get("/api/boom", headers={"X-Request-ID": "test-req-12345"})
    assert res.status_code == 402
    assert res.json() == {
        "error": {
            "code": "budget_exceeded",
            "message": "Monthly LLM budget reached.",
            "request_id": "test-req-12345",
        }
    }


def test_unknown_route_uses_error_format(client: TestClient) -> None:
    res = client.get("/api/nope")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"
