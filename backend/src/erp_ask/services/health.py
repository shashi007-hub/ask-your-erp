"""Health checks: can we reach both databases? Is the schema index built?"""

import asyncio
from dataclasses import dataclass
from typing import Protocol

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

log = structlog.get_logger(__name__)


@dataclass(frozen=True)
class HealthReport:
    erp_db: bool
    app_db: bool
    index: bool
    llm: str

    @property
    def status(self) -> str:
        return "ok" if self.erp_db and self.app_db else "degraded"


async def _ping(engine: AsyncEngine, name: str, timeout_s: float) -> bool:
    try:
        async with asyncio.timeout(timeout_s), engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        log.warning("db_unreachable", db=name, error_type=type(exc).__name__)
        return False


class IndexState(Protocol):
    ready: bool


class HealthService:
    def __init__(
        self, app_db: AsyncEngine, erp_db: AsyncEngine, llm_provider: str, index: IndexState
    ) -> None:
        self._app_db = app_db
        self._erp_db = erp_db
        self._llm_provider = llm_provider
        self._index = index
        self._timeout_s = 2.0

    async def check(self) -> HealthReport:
        app_ok, erp_ok = await asyncio.gather(
            _ping(self._app_db, "app", self._timeout_s),
            _ping(self._erp_db, "erp", self._timeout_s),
        )
        ready = self._index.ready
        return HealthReport(erp_db=erp_ok, app_db=app_ok, index=ready, llm=self._llm_provider)
