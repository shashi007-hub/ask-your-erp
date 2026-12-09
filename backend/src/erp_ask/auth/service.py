"""Login, logout, session lookup and demo-user seeding."""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

import structlog

from erp_ask.auth.passwords import PasswordHasher
from erp_ask.auth.tokens import SessionTokens
from erp_ask.domain.errors import UnauthenticatedError
from erp_ask.domain.models import SessionRecord, User
from erp_ask.domain.ports import Clock, SessionRepository, UserRepository

log = structlog.get_logger(__name__)
BAD_LOGIN = "Invalid username or password."


@dataclass(frozen=True)
class LoginResult:
    user: User
    session_token: str
    csrf_token: str
    expires_at: datetime


@dataclass(frozen=True)
class Principal:
    user: User
    session_id: uuid.UUID


@dataclass(frozen=True)
class AuthDeps:
    users: UserRepository
    sessions: SessionRepository
    hasher: PasswordHasher
    tokens: SessionTokens
    clock: Clock


class AuthService:
    def __init__(self, deps: AuthDeps, session_ttl: timedelta) -> None:
        self._d = deps
        self._ttl = session_ttl

    async def login(self, username: str, password: str) -> LoginResult:
        creds = await self._d.users.get_credentials(username)
        ok = self._d.hasher.verify(creds.password_hash if creds else None, password)
        if creds is None or not ok:
            log.info("login_failed")
            raise UnauthenticatedError(BAD_LOGIN)
        now = self._d.clock.now()
        session = SessionRecord(id=uuid.uuid4(), user_id=creds.user.id, expires_at=now + self._ttl)
        await self._d.sessions.add(session)
        log.info("login_ok", user_id=str(creds.user.id))
        return LoginResult(
            user=creds.user,
            session_token=self._d.tokens.session_token(session.id),
            csrf_token=self._d.tokens.csrf_token(session.id),
            expires_at=session.expires_at,
        )

    async def authenticate(self, session_token: str | None) -> Principal:
        """Resolve a session cookie to the logged-in user, or raise UnauthenticatedError."""
        session_id = self._d.tokens.parse_session_token(session_token or "")
        session = await self._d.sessions.get(session_id) if session_id else None
        if session is None or not session.is_active(self._d.clock.now()):
            raise UnauthenticatedError("Please log in.")
        user = await self._d.users.get(session.user_id)
        if user is None:
            raise UnauthenticatedError("Please log in.")
        return Principal(user=user, session_id=session.id)

    async def logout(self, principal: Principal) -> None:
        await self._d.sessions.revoke(principal.session_id, self._d.clock.now())

    async def ensure_user(self, username: str, password: str, is_admin: bool) -> None:
        if await self._d.users.get_credentials(username) is not None:
            return
        user = User(id=uuid.uuid4(), username=username, is_admin=is_admin)
        await self._d.users.add(user, self._d.hasher.hash(password))
        log.info("user_seeded", username=username)
