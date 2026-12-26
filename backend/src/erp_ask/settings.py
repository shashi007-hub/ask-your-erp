"""Application settings, read from environment variables and `.env`.

Only the container builds Settings; modules receive what they need from it.
"""

from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/src/erp_ask/settings.py -> repo root (in Docker: /app)
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env",),
        env_file_encoding="utf-8",
        extra="ignore",
        validate_default=True,
    )

    # "production" (set by the Docker image) refuses to start with unsafe settings and hides the
    # API docs; see production_checks.py
    app_env: Literal["development", "production"] = "development"

    # Visitors get a private guest account by themselves (POST /api/auth/guest); no login.
    guest_access: bool = True
    guest_days: int = 7  # then the guest and their questions are deleted
    guests_per_hour_per_ip: int = 20

    # Named accounts, created or updated from here at every start; empty password = no account
    demo_username: str = "demo"
    demo_password: SecretStr = SecretStr("")
    demo_is_admin: bool = True  # must be false in production
    admin_username: str = "admin"
    admin_password: SecretStr = SecretStr("")

    # Auth
    session_secret: SecretStr
    session_ttl_minutes: int = 480
    cookie_secure: bool = False
    cookie_path: str = "/"  # the path the app lives under, e.g. /askyourerp/
    frontend_origin: str = "http://localhost:4200"

    # ERP database (read-only access only)
    erp_db_host: str = "odoo-db"
    erp_db_port: int = 5432
    erp_db_name: str = "odoo"
    erp_db_readonly_user: str = "erp_reader"
    erp_db_readonly_password: SecretStr
    erp_db_introspect_user: str = "erp_reader"
    erp_statement_timeout_ms: int = 10_000
    erp_max_rows: int = 1_000

    # App database
    app_database_url: SecretStr

    # LLM
    llm_provider: Literal["sarvam", "stub"] = "sarvam"
    sarvam_api_key: SecretStr = SecretStr("")
    sarvam_base_url: str = "https://api.sarvam.ai/v2"
    models_config: Path = Path("config/models.yaml")
    pricing_config: Path = Path("config/pricing.yaml")

    # Local models
    embedding_model: str = "BAAI/bge-m3"
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    model_cache_dir: Path = Path("/models")

    # Pipelines (config/pipelines/*.yaml; "default" questions use default_pipeline)
    pipeline_config_dir: Path = Path("config/pipelines")
    indexing_config: Path = Path("config/indexing.yaml")
    overrides_config: Path = Path("config/overrides.yaml")
    glossary_config: Path = Path("config/glossary.yaml")
    describe_prompt: str = "describe_table"  # describe_table_generic for non-Odoo databases (BIRD)
    rerank_cache: Path | None = None  # eval only: reuse cross-encoder scores across runs
    reranker_url: str = ""  # eval only: llama.cpp /rerank on the host GPU (make reranker-gpu)
    llm_call_source: Literal["app", "eval"] = "app"  # eval CLIs set "eval" (Spend separates it)
    login_attempts_per_minute: int = 5  # per client IP; only the stub e2e run raises it
    stub_llm_rules: Path = Path("config/stub_llm.yaml")  # scripted answers for LLM_PROVIDER=stub
    default_pipeline: str = "app"
    questions_per_minute: int = 10  # per user
    questions_per_day_per_ip: int = 100
    max_concurrent_questions: int = 4  # whole server; also bounds budget overshoot

    # Budget
    monthly_budget_inr: Decimal = Decimal("2000")
    hard_stop_at_budget: bool = True
    daily_budget_inr: Decimal = Decimal("0")  # always a hard stop; 0 = off (not in production)

    # Observability
    log_level: str = "INFO"

    @field_validator(
        "models_config",
        "pricing_config",
        "pipeline_config_dir",
        "stub_llm_rules",
        "indexing_config",
        "overrides_config",
        "glossary_config",
    )
    @classmethod
    def _from_repo_root(cls, path: Path) -> Path:
        """Relative config paths are relative to the repo root, wherever the app starts."""
        return path if path.is_absolute() else REPO_ROOT / path
