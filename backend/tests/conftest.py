from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from erp_ask.container import Container, build_container
from erp_ask.main import create_app
from erp_ask.settings import Settings
from tests.fakes import FakeClock, HashEmbedder, memory_repositories

DEMO_PASSWORD = "demo-password"


@pytest.fixture
def settings() -> Settings:
    """Settings that never read .env; databases are not contacted unless a test does so."""
    return Settings(
        _env_file=None,
        demo_password=SecretStr(DEMO_PASSWORD),
        session_secret=SecretStr("x" * 64),
        erp_db_readonly_password=SecretStr("unused"),
        erp_db_host="localhost",
        erp_db_port=1,  # nothing listens: the schema index stays "not ready" in unit tests
        app_database_url=SecretStr("postgresql+psycopg://app:app@localhost:1/app"),
        llm_provider="stub",
    )


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def container(settings: Settings, clock: FakeClock) -> Container:
    """The real object graph with in-memory repositories and a fake clock."""
    return build_container(
        settings, repos=memory_repositories(), clock=clock, embedder=HashEmbedder()
    )


@pytest.fixture
def app(settings: Settings, container: Container) -> FastAPI:
    return create_app(settings, container)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def logged_in(client: TestClient) -> TestClient:
    """A client with a demo session; sends the CSRF header on every request."""
    res = client.post("/api/auth/login", json={"username": "demo", "password": DEMO_PASSWORD})
    assert res.status_code == 200
    client.headers["X-CSRF-Token"] = client.cookies["csrf_token"]
    return client
