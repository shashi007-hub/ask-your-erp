"""What a visitor on the shared, non-admin demo account can and cannot do."""

from collections.abc import Iterator
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from erp_ask.api.client_ip import client_key
from erp_ask.auth.rate_limit import RateLimiter
from erp_ask.container import Container, build_container
from erp_ask.domain.errors import BudgetExceededError, RateLimitedError
from erp_ask.domain.models import LlmCall
from erp_ask.llm.budget import BudgetGuard
from erp_ask.main import create_app
from erp_ask.settings import Settings
from tests.conftest import DEMO_PASSWORD
from tests.fakes import FakeClock, HashEmbedder, memory_repositories

ASK = {"question": "How many customers?"}


@pytest.fixture
def visitor(settings: Settings, clock: FakeClock) -> Iterator[TestClient]:
    public = settings.model_copy(
        update={"demo_is_admin": False, "cookie_secure": True, "questions_per_day_per_ip": 2}
    )
    container = build_container(public, memory_repositories(), clock, embedder=HashEmbedder())
    with TestClient(create_app(public, container), base_url="https://testserver") as client:
        body = {"username": "demo", "password": DEMO_PASSWORD}
        assert client.post("/api/auth/login", json=body).json()["is_admin"] is False
        client.headers["X-CSRF-Token"] = client.cookies["csrf_token"]
        yield client


def test_visitor_cannot_use_admin_actions(visitor: TestClient) -> None:
    budget = {"monthly_inr": 99999, "hard_stop": False}
    assert visitor.put("/api/usage/budget", json=budget).status_code == 403
    rebuild = visitor.post("/api/admin/index/rebuild", json={"describe_missing": True})
    assert rebuild.status_code == 403
    assert visitor.get(f"/api/admin/jobs/{uuid4()}").status_code == 403
    full = visitor.post("/api/questions", json={**ASK, "config": "full_schema"})
    assert full.status_code == 403


def test_daily_question_limit_per_ip(visitor: TestClient, clock: FakeClock) -> None:
    # 409: past the limits, the schema index is just not loaded in unit tests
    assert [visitor.post("/api/questions", json=ASK).status_code for _ in range(3)] == [
        409,
        409,
        429,
    ]
    clock.advance(timedelta(hours=7))
    assert visitor.post("/api/questions", json=ASK).status_code == 429


def test_https_responses_carry_hsts_and_are_not_cached(visitor: TestClient) -> None:
    headers = visitor.get("/api/auth/me").headers
    assert "max-age" in headers["strict-transport-security"]
    assert headers["cache-control"] == "no-store"


def test_oversized_bodies_are_refused_before_login(client: TestClient) -> None:
    big = b"x" * 70_000
    assert client.post("/api/auth/login", content=big).status_code == 413
    chunked = client.post("/api/auth/login", content=iter([big[:40_000], big[:40_000]]))
    assert chunked.status_code == 413
    assert chunked.json()["error"]["code"] == "payload_too_large"


@pytest.mark.parametrize(
    ("host", "key"),
    [
        ("203.0.113.7", "203.0.113.7"),
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("2001:db8:1:2:aaaa::1", "2001:db8:1:2::/64"),
    ],
)
def test_client_key_groups_ipv6_by_network(host: str, key: str) -> None:
    assert client_key(Request({"type": "http", "client": (host, 1)})) == key


def test_rate_limiter_forgets_quiet_keys(clock: FakeClock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("erp_ask.auth.rate_limit.SWEEP_AT_KEYS", 3)
    limiter = RateLimiter(1, timedelta(minutes=1), clock)
    for key in ("a", "b", "c"):
        limiter.hit(key)
    with pytest.raises(RateLimitedError):
        limiter.hit("a")  # a sweep must not drop active keys
    clock.advance(timedelta(minutes=2))
    limiter.hit("d")
    assert set(limiter._hits) == {"d"}


async def test_daily_budget_stops_calls_until_tomorrow(clock: FakeClock) -> None:
    repos = memory_repositories()
    spent = Decimal("5")
    await repos.llm_calls.add(LlmCall("sql", "m", 1, 1, 0, 0, False, spent, 1, clock.now()))
    guard = BudgetGuard(repos.budget, repos.llm_calls, clock, daily_inr=spent)
    with pytest.raises(BudgetExceededError):
        await guard.ensure_available()
    clock.advance(timedelta(days=1))
    await guard.ensure_available()


async def test_restart_applies_new_password_and_role(container: Container) -> None:
    await container.auth.ensure_user("demo", "old-password", True)
    await container.auth.ensure_user("demo", "new-password", False)
    assert (await container.auth.login("demo", "new-password")).user.is_admin is False
