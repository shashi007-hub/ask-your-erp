"""Async engines for the two databases. The ERP engine always logs in as the read-only role."""

from sqlalchemy import URL, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from erp_ask.settings import Settings


def create_app_engine(settings: Settings) -> AsyncEngine:
    url = make_url(settings.app_database_url.get_secret_value())
    return create_async_engine(url, pool_pre_ping=True)


def erp_readonly_url(settings: Settings) -> URL:
    return URL.create(
        "postgresql+psycopg",
        username=settings.erp_db_readonly_user,
        password=settings.erp_db_readonly_password.get_secret_value(),
        host=settings.erp_db_host,
        port=settings.erp_db_port,
        database=settings.erp_db_name,
    )


def create_erp_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(erp_readonly_url(settings), pool_pre_ping=True, pool_size=5)
