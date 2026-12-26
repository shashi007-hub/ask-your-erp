"""Refuses to start a public deployment with development settings (APP_ENV=production).

The Docker image sets APP_ENV=production; docker-compose.yml (local) sets it to development.
Messages name the variable to fix and never contain its value.
"""

from sqlalchemy import make_url

from erp_ask.settings import Settings

PLACEHOLDERS = ("change-me", "generate-with", "changeme", "example")
MIN_DEMO_PASSWORD = 12
MIN_ADMIN_PASSWORD = 16
MIN_DB_PASSWORD = 16


class InsecureSettingsError(RuntimeError):
    pass


def ensure_production_ready(settings: Settings) -> None:
    if settings.app_env != "production":
        return
    problems = [*_account_problems(settings), *_web_problems(settings), *_db_problems(settings)]
    if settings.daily_budget_inr <= 0:
        problems.append("DAILY_BUDGET_INR must be above 0")
    if problems:
        raise InsecureSettingsError("Unsafe production settings: " + "; ".join(problems))


def _weak(value: str, min_length: int) -> bool:
    return len(value) < min_length or any(p in value.lower() for p in PLACEHOLDERS)


def _account_problems(s: Settings) -> list[str]:
    problems = []
    demo = s.demo_password.get_secret_value()
    if demo and s.demo_is_admin:
        problems.append("DEMO_IS_ADMIN must be false (or leave DEMO_PASSWORD empty)")
    if demo and _weak(demo, MIN_DEMO_PASSWORD):
        problems.append(f"DEMO_PASSWORD needs {MIN_DEMO_PASSWORD}+ characters, no placeholder")
    admin = s.admin_password.get_secret_value()
    if admin and _weak(admin, MIN_ADMIN_PASSWORD):
        problems.append(f"ADMIN_PASSWORD needs {MIN_ADMIN_PASSWORD}+ characters (or leave empty)")
    if admin and admin == demo:
        problems.append("ADMIN_PASSWORD must differ from DEMO_PASSWORD")
    if admin and s.admin_username == s.demo_username:
        problems.append("ADMIN_USERNAME must differ from DEMO_USERNAME")
    if _weak(s.session_secret.get_secret_value(), 32):
        problems.append("SESSION_SECRET must be random (openssl rand -hex 32)")
    return problems


def _web_problems(s: Settings) -> list[str]:
    problems = []
    if not s.cookie_secure:
        problems.append("COOKIE_SECURE must be true")
    if not s.frontend_origin.startswith("https://"):
        problems.append("FRONTEND_ORIGIN must be https")
    return problems


def _db_problems(s: Settings) -> list[str]:
    problems = []
    if _weak(s.erp_db_readonly_password.get_secret_value(), MIN_DB_PASSWORD):
        problems.append(f"ERP_DB_READONLY_PASSWORD needs {MIN_DB_PASSWORD}+ characters")
    if _weak(make_url(s.app_database_url.get_secret_value()).password or "", MIN_DB_PASSWORD):
        problems.append(f"the password in APP_DATABASE_URL needs {MIN_DB_PASSWORD}+ characters")
    if s.erp_db_readonly_user in ("odoo", "postgres"):
        problems.append("ERP_DB_READONLY_USER must be the read-only role, not an admin")
    return problems
