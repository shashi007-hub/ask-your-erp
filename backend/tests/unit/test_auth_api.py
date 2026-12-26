from datetime import timedelta
from typing import cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.conftest import DEMO_PASSWORD
from tests.fakes import FakeClock


def login(client: TestClient, password: str = DEMO_PASSWORD, username: str = "demo") -> int:
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    return res.status_code


def test_login_sets_cookies_and_me_returns_user(client: TestClient) -> None:
    assert login(client) == 200
    assert client.cookies.get("session") and client.cookies.get("csrf_token")
    me = client.get("/api/auth/me").json()
    assert me["username"] == "demo" and me["is_admin"] is True


def test_wrong_password_and_unknown_user_get_the_same_answer(client: TestClient) -> None:
    bad_pw = client.post("/api/auth/login", json={"username": "demo", "password": "nope"})
    no_user = client.post("/api/auth/login", json={"username": "ghost", "password": "nope"})
    assert bad_pw.status_code == no_user.status_code == 401
    assert bad_pw.json()["error"]["message"] == no_user.json()["error"]["message"]


def test_sixth_login_attempt_in_a_minute_is_rate_limited(
    client: TestClient, clock: FakeClock
) -> None:
    for _ in range(5):
        assert login(client, password="wrong") == 401
    assert login(client) == 429
    clock.advance(timedelta(seconds=61))
    assert login(client) == 200


def test_protected_route_without_session_is_401(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401
    client.cookies.set("session", "deadbeef.forged")
    assert client.get("/api/auth/me").status_code == 401


def test_logout_requires_csrf_then_revokes_session(client: TestClient) -> None:
    login(client)
    no_header = client.post("/api/auth/logout")
    assert no_header.status_code == 403
    assert no_header.json()["error"]["code"] == "csrf_failed"
    wrong = client.post("/api/auth/logout", headers={"X-CSRF-Token": "guess"})
    assert wrong.status_code == 403

    csrf = client.cookies["csrf_token"]
    session = client.cookies["session"]
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    client.cookies.set("session", session)  # replaying the old cookie must not work
    assert client.get("/api/auth/me").status_code == 401


def test_session_expires_after_ttl(client: TestClient, clock: FakeClock) -> None:
    login(client)
    clock.advance(timedelta(minutes=481))
    assert client.get("/api/auth/me").status_code == 401


def test_cookies_stay_within_the_path_of_the_app(client: TestClient) -> None:
    app = cast(FastAPI, client.app)
    app.state.container.settings.cookie_path = "/askyourerp/"
    cookies = client.post("/api/auth/guest").headers.get_list("set-cookie")
    assert len(cookies) == 2 and all("Path=/askyourerp/;" in c for c in cookies)
