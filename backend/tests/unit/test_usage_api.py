import uuid
from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from erp_ask.container import Container
from erp_ask.domain.models import BudgetSettings, LlmCall
from tests.fakes import FakeClock


async def seed(container: Container, clock: FakeClock) -> None:
    """3 calls today (2 for one question, 1 estimated, no question) and 1 two days ago."""
    question = uuid.uuid4()
    now = clock.now()

    def call(cost: str, at_delta: timedelta, qid: uuid.UUID | None, estimated: bool) -> LlmCall:
        return LlmCall(
            step="generate_sql",
            model="m",
            prompt_tokens=100,
            completion_tokens=10,
            cached_tokens=0,
            reasoning_tokens=0,
            tokens_estimated=estimated,
            cost_inr=Decimal(cost),
            latency_ms=500,
            at=now + at_delta,
            question_id=qid,
        )

    for c in (
        call("0.30", timedelta(days=-2), None, False),
        call("0.10", timedelta(), question, False),
        call("0.10", timedelta(), question, False),
        call("0.50", timedelta(), None, True),
    ):
        await container.repos.llm_calls.add(c)
    await container.repos.budget.save(BudgetSettings(Decimal("2.00"), hard_stop=True))


async def test_summary_reports_spend_budget_and_averages(
    logged_in: TestClient, container: Container, clock: FakeClock
) -> None:
    await seed(container, clock)
    today = clock.now().date().isoformat()
    body = logged_in.get(f"/api/usage/summary?from={today}&to={today}").json()
    assert body["total_inr"] == 0.7 and body["calls"] == 3
    assert body["estimated_share"] == 1 / 3
    assert body["avg_per_question_inr"] == 0.2  # one question, 0.10 + 0.10
    assert body["budget"].pop("projected_inr") > 1.0  # month-end projection from today's rate
    assert body["budget"] == {
        "monthly_inr": 2.0,
        "used_inr": 1.0,
        "used_pct": 50.0,
        "hard_stop": True,
    }  # month-to-date incl. 2 days ago


async def test_daily_has_one_entry_per_day_including_empty_days(
    logged_in: TestClient, container: Container, clock: FakeClock
) -> None:
    await seed(container, clock)
    today = clock.now().date()
    start = (today - timedelta(days=2)).isoformat()
    days = logged_in.get(f"/api/usage/daily?from={start}&to={today}").json()["days"]
    assert [(d["total_inr"], d["calls"]) for d in days] == [(0.3, 1), (0.0, 0), (0.7, 3)]


async def test_calls_are_paged_newest_first(
    logged_in: TestClient, container: Container, clock: FakeClock
) -> None:
    await seed(container, clock)
    first = logged_in.get("/api/usage/calls?limit=3").json()
    assert [c["id"] for c in first["items"]] == [4, 3, 2] and first["next_cursor"] == "2"
    rest = logged_in.get(f"/api/usage/calls?limit=3&cursor={first['next_cursor']}").json()
    assert [c["id"] for c in rest["items"]] == [1] and rest["next_cursor"] is None


def test_budget_update_needs_csrf_and_is_returned(logged_in: TestClient) -> None:
    new = {"monthly_inr": 500.0, "hard_stop": False}
    no_csrf = logged_in.put("/api/usage/budget", json=new, headers={"X-CSRF-Token": ""})
    assert no_csrf.status_code == 403
    assert logged_in.put("/api/usage/budget", json=new).json() == new
    assert logged_in.get("/api/usage/budget").json() == new


def test_usage_requires_login(client: TestClient) -> None:
    assert client.get("/api/usage/summary").status_code == 401


def test_currencies_serves_display_rates_from_pricing_config(logged_in: TestClient) -> None:
    body = logged_in.get("/api/usage/currencies").json()
    assert body["base"] == "INR"
    eur = next(r for r in body["rates"] if r["code"] == "EUR")
    assert eur["inr_per_unit"] > 0
