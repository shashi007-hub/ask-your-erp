from datetime import timedelta
from typing import cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from erp_ask.container import Container, build_container
from erp_ask.main import create_app
from erp_ask.settings import Settings
from tests.fakes import FakeClock, HashEmbedder, MemoryUsers, memory_repositories


def test_a_visitor_gets_a_private_non_admin_session(client: TestClient, app: FastAPI) -> None:
    user = client.post("/api/auth/guest").json()
    assert user["is_admin"] is False and user["username"].startswith("guest-")
    assert client.get("/api/auth/me").json() == user
    assert client.post("/api/auth/logout").status_code == 403  # guests need the CSRF header too

    other = TestClient(app).post("/api/auth/guest").json()
    assert other["id"] != user["id"]


def test_nobody_can_log_in_to_a_guest_account(client: TestClient) -> None:
    name = client.post("/api/auth/guest").json()["username"]
    login = client.post("/api/auth/login", json={"username": name, "password": "!"})
    assert login.status_code == 401


def test_guest_creation_is_rate_limited_per_ip(client: TestClient) -> None:
    codes = [client.post("/api/auth/guest").status_code for _ in range(21)]
    assert codes == [200] * 20 + [429]


def test_guest_session_lasts_a_week_and_cleanup_runs_hourly(
    client: TestClient, container: Container, clock: FakeClock
) -> None:
    start = clock.now()
    client.post("/api/auth/guest")
    client.post("/api/auth/guest")
    users = cast(MemoryUsers, container.repos.users)
    assert users.cutoffs == [start - timedelta(days=7)]
    clock.advance(timedelta(days=6))
    assert client.get("/api/auth/me").status_code == 200
    clock.advance(timedelta(days=2))
    assert client.get("/api/auth/me").status_code == 401


def test_guest_access_can_be_turned_off(settings: Settings, clock: FakeClock) -> None:
    closed = settings.model_copy(update={"guest_access": False})
    container = build_container(closed, memory_repositories(), clock, embedder=HashEmbedder())
    with TestClient(create_app(closed, container)) as client:
        assert client.post("/api/auth/guest").status_code == 403
