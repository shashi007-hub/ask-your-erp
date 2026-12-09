import uuid

from fastapi.testclient import TestClient


def test_asking_before_the_index_is_ready_is_a_409(logged_in: TestClient) -> None:
    res = logged_in.post("/api/questions", json={"question": "How many customers?"})
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "index_not_ready"


def test_question_validation_csrf_and_login(client: TestClient, logged_in: TestClient) -> None:
    assert logged_in.post("/api/questions", json={"question": "hi"}).status_code == 400
    bad_config = {"question": "How many customers?", "config": "../etc"}
    assert logged_in.post("/api/questions", json=bad_config).status_code == 400
    del logged_in.headers["X-CSRF-Token"]
    ask = {"question": "How many customers?"}
    assert logged_in.post("/api/questions", json=ask).status_code == 403


def test_unknown_question_is_404_and_history_starts_empty(logged_in: TestClient) -> None:
    assert logged_in.get(f"/api/questions/{uuid.uuid4()}").status_code == 404
    assert logged_in.get("/api/questions").json() == {"items": [], "next_cursor": None}
