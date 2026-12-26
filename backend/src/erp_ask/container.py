"""Composition root: builds the object graph from Settings. All wiring lives here."""

from dataclasses import dataclass
from datetime import timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.auth.guests import GuestService
from erp_ask.auth.passwords import PasswordHasher
from erp_ask.auth.rate_limit import RateLimiter
from erp_ask.auth.service import AuthDeps, AuthService
from erp_ask.auth.tokens import SessionTokens
from erp_ask.domain.models import BudgetSettings
from erp_ask.domain.ports import (
    BudgetRepository,
    Clock,
    Embedder,
    LlmCallRepository,
    SessionRepository,
    SystemClock,
    UserRepository,
)
from erp_ask.domain.questions import QuestionRepository
from erp_ask.domain.usage import UsageQueries
from erp_ask.index_wiring import IndexParts, build_index_parts
from erp_ask.llm.client import LLMClient
from erp_ask.llm.display_rates import DisplayRate, load_display_rates
from erp_ask.llm.factory import LLM_TIMEOUT, metered_client, provider_client
from erp_ask.llm.models_config import ModelCatalog
from erp_ask.local_models.embedder import BgeEmbedder
from erp_ask.persistence.db import create_app_engine, create_erp_engine
from erp_ask.persistence.repositories.budget import SqlBudgetRepository
from erp_ask.persistence.repositories.llm_calls import SqlLlmCallRepository
from erp_ask.persistence.repositories.questions import SqlQuestionRepository
from erp_ask.persistence.repositories.sessions import SqlSessionRepository
from erp_ask.persistence.repositories.usage import SqlUsageQueries
from erp_ask.persistence.repositories.users import SqlUserRepository
from erp_ask.question_wiring import QuestionInputs, QuestionParts, build_question_parts
from erp_ask.services.health import HealthService
from erp_ask.services.usage import UsageService
from erp_ask.settings import Settings


@dataclass(frozen=True)
class Repositories:
    users: UserRepository
    sessions: SessionRepository
    budget: BudgetRepository
    llm_calls: LlmCallRepository
    usage: UsageQueries
    questions: QuestionRepository


@dataclass(frozen=True)
class Container:
    settings: Settings
    app_db: AsyncEngine
    erp_db: AsyncEngine
    http: httpx.AsyncClient
    repos: Repositories
    tokens: SessionTokens
    auth: AuthService
    login_limiter: RateLimiter
    guests: GuestService
    guest_limiter: RateLimiter
    health: HealthService
    usage: UsageService
    models: ModelCatalog
    display_rates: list[DisplayRate]
    llm: LLMClient  # always the metered chain; nothing else calls a provider
    questions: QuestionParts
    index: IndexParts

    async def bootstrap(self) -> None:
        """Seed what the app needs to start: the accounts and the budget row."""
        s = self.settings
        if demo_password := s.demo_password.get_secret_value():
            await self.auth.ensure_user(s.demo_username, demo_password, s.demo_is_admin)
        if admin_password := s.admin_password.get_secret_value():
            await self.auth.ensure_user(s.admin_username, admin_password, True)
        if await self.repos.budget.get() is None:
            await self.repos.budget.save(
                BudgetSettings(s.monthly_budget_inr, s.hard_stop_at_budget)
            )
        self.questions.schema.start()

    async def aclose(self) -> None:
        await self.questions.schema.stop()
        await self.http.aclose()
        await self.app_db.dispose()
        await self.erp_db.dispose()


def sql_repositories(engine: AsyncEngine, call_source: str = "app") -> Repositories:
    return Repositories(
        users=SqlUserRepository(engine),
        sessions=SqlSessionRepository(engine),
        budget=SqlBudgetRepository(engine),
        llm_calls=SqlLlmCallRepository(engine, call_source),
        usage=SqlUsageQueries(engine),
        questions=SqlQuestionRepository(engine),
    )


def build_container(
    settings: Settings,
    repos: Repositories | None = None,
    clock: Clock | None = None,
    llm_provider: LLMClient | None = None,
    embedder: Embedder | None = None,
) -> Container:
    """Tests pass in-memory `repos`, a fake `clock` and a fake `llm_provider`."""
    clock = clock or SystemClock()
    app_db = create_app_engine(settings)
    erp_db = create_erp_engine(settings)
    http = httpx.AsyncClient(timeout=LLM_TIMEOUT)
    repos = repos or sql_repositories(app_db, settings.llm_call_source)
    tokens = SessionTokens(settings.session_secret.get_secret_value())
    auth_deps = AuthDeps(repos.users, repos.sessions, PasswordHasher(), tokens, clock)
    auth = AuthService(auth_deps, timedelta(minutes=settings.session_ttl_minutes))
    guest_life = timedelta(days=settings.guest_days) if settings.guest_access else None
    provider = llm_provider or provider_client(settings, http)
    models = ModelCatalog.load(settings.models_config)
    llm = metered_client(provider, settings, repos.llm_calls, repos.budget, clock)
    embedder = embedder or BgeEmbedder(models.embedding_model)
    index = build_index_parts(settings, erp_db, app_db, llm, models, embedder, repos.llm_calls)
    questions = build_question_parts(
        QuestionInputs(
            settings=settings,
            erp_db=erp_db,
            llm=llm,
            models=models,
            schema=index.schema,
            questions=repos.questions,
            calls=repos.llm_calls,
            budget=repos.budget,
            clock=clock,
        )
    )
    return Container(
        settings=settings,
        app_db=app_db,
        erp_db=erp_db,
        http=http,
        models=models,
        questions=questions,
        index=index,
        display_rates=load_display_rates(settings.pricing_config),
        llm=llm,
        repos=repos,
        tokens=tokens,
        auth=auth,
        guests=GuestService(auth_deps, auth, guest_life),
        guest_limiter=RateLimiter(settings.guests_per_hour_per_ip, timedelta(hours=1), clock),
        login_limiter=RateLimiter(settings.login_attempts_per_minute, timedelta(minutes=1), clock),
        health=HealthService(app_db, erp_db, settings.llm_provider, questions.schema),
        usage=UsageService(repos.usage, repos.budget, clock),
    )
