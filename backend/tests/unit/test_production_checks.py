import pytest
from pydantic import SecretStr

from erp_ask.main import create_app
from erp_ask.production_checks import InsecureSettingsError, ensure_production_ready
from erp_ask.settings import Settings

SAFE: dict[str, object] = {
    "app_env": "production",
    "demo_password": SecretStr("visitor-password"),
    "demo_is_admin": False,
    "admin_password": SecretStr("a-long-admin-password"),
    "session_secret": SecretStr("f" * 64),
    "cookie_secure": True,
    "frontend_origin": "https://erp.test",
    "erp_db_readonly_password": SecretStr("r" * 24),
    "app_database_url": SecretStr(f"postgresql+psycopg://app:{'p' * 24}@db/app"),
    "daily_budget_inr": 50,
}


def make(**changes: object) -> Settings:
    return Settings(_env_file=None, **{**SAFE, **changes})  # type: ignore[arg-type]


def test_safe_settings_pass_and_hide_the_api_docs() -> None:
    ensure_production_ready(make())
    app = create_app(make())
    assert app.docs_url is None and app.openapi_url is None


@pytest.mark.parametrize(
    ("changes", "variable"),
    [
        ({"demo_is_admin": True}, "DEMO_IS_ADMIN"),
        ({"demo_password": SecretStr("change-me-please")}, "DEMO_PASSWORD"),
        ({"admin_password": SecretStr("visitor-password")}, "ADMIN_PASSWORD must differ"),
        ({"session_secret": SecretStr("generate-with-openssl-rand-hex-32")}, "SESSION_SECRET"),
        ({"cookie_secure": False}, "COOKIE_SECURE"),
        ({"app_database_url": SecretStr("postgresql+psycopg://app:app@db/app")}, "APP_DATABASE"),
        ({"erp_db_readonly_password": SecretStr("change-me")}, "ERP_DB_READONLY_PASSWORD"),
        ({"daily_budget_inr": 0}, "DAILY_BUDGET_INR"),
    ],
)
def test_unsafe_settings_stop_the_app(changes: dict[str, object], variable: str) -> None:
    with pytest.raises(InsecureSettingsError, match=variable) as err:
        create_app(make(**changes))
    assert "visitor-password" not in str(err.value)  # names variables, never values
    ensure_production_ready(make(**changes, app_env="development"))
