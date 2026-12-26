"""Guest accounts: a visitor gets a private, non-admin account without a login form.

A real account per visitor keeps every other rule unchanged: history is private, CSRF is tied to
the session, and limits count per person. Old guests are deleted as new ones arrive.
"""

import uuid
from datetime import datetime, timedelta

import structlog

from erp_ask.auth.service import AuthDeps, AuthService, LoginResult
from erp_ask.domain.errors import ForbiddenError
from erp_ask.domain.models import GUEST_PREFIX, User

log = structlog.get_logger(__name__)
NO_PASSWORD = "!"  # not a valid hash, so nobody can log in to a guest account with a password
CLEANUP_EVERY = timedelta(hours=1)


class GuestService:
    def __init__(self, deps: AuthDeps, auth: AuthService, lifetime: timedelta | None) -> None:
        self._d = deps
        self._auth = auth
        self._lifetime = lifetime  # None = guest access is off
        self._next_cleanup: datetime | None = None

    async def enter(self) -> LoginResult:
        if self._lifetime is None:
            raise ForbiddenError("Guest access is off.")
        await self._clean_up(self._lifetime)
        user_id = uuid.uuid4()
        user = User(id=user_id, username=f"{GUEST_PREFIX}{user_id.hex}", is_admin=False)
        await self._d.users.add(user, NO_PASSWORD)
        return await self._auth.start_session(user, self._lifetime)

    async def _clean_up(self, lifetime: timedelta) -> None:
        now = self._d.clock.now()
        if self._next_cleanup is not None and now < self._next_cleanup:
            return
        self._next_cleanup = now + CLEANUP_EVERY
        deleted = await self._d.users.delete_guests_before(now - lifetime)
        log.info("old_guests_deleted", count=deleted)
