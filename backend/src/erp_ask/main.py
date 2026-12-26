"""App factory. Run with: uvicorn --factory erp_ask.main:create_app"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from erp_ask.api.body_limit import BodyLimitMiddleware
from erp_ask.api.errors import install_error_handlers
from erp_ask.api.request_id import RequestIdMiddleware
from erp_ask.api.routers import admin, auth, currencies, health, questions, schema, usage
from erp_ask.api.security_headers import SecurityHeadersMiddleware
from erp_ask.container import Container, build_container
from erp_ask.logging_config import configure_logging
from erp_ask.production_checks import ensure_production_ready
from erp_ask.settings import Settings


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    """Build the app. Tests may pass a ready container; otherwise one is built at startup."""
    resolved = settings or Settings()
    ensure_production_ready(resolved)
    public = resolved.app_env == "production"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(resolved.log_level)
        app.state.container = container or build_container(resolved)
        await app.state.container.bootstrap()
        try:
            yield
        finally:
            await app.state.container.aclose()

    app = FastAPI(
        title="Ask Your ERP API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if public else "/api/docs",
        redoc_url=None,
        openapi_url=None if public else "/api/openapi.json",
    )
    app.add_middleware(BodyLimitMiddleware)  # innermost: its 413 still gets id and headers
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(SecurityHeadersMiddleware, https=resolved.cookie_secure)
    install_error_handlers(app)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(usage.router, prefix="/api")
    app.include_router(currencies.router, prefix="/api")
    app.include_router(questions.router, prefix="/api")
    app.include_router(schema.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    return app
