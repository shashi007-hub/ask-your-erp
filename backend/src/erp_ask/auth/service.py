"""Login, logout, session lookup and demo-user seeding."""

import asyncio
import uuid
from dataclasses import dataclass, replace
from datetime import timedelta

import structlog

from erp_ask.auth.passwords import PasswordHasher
from erp_ask.auth.tokens import SessionTokens
from erp_ask.domain.errors import UnauthenticatedError
from erp_ask.domain.models import SessionRecord, User
from erp_ask.domain.ports import Clock, SessionRepository, UserRepository

log = structlog.get_logger(__name__)
MAX_PARALLEL_HASHES = 2  # each Argon2 check takes ~64 MB and a full core
BAD_LOGIN = "Invalid username or password."


@dataclass(frozen=True)
class LoginResult:
    user: User
    session_token: str
    csrf_token: str
    max_age_s: int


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
        self._hash_slots = asyncio.Semaphore(MAX_PARALLEL_HASHES)

    async def login(self, username: str, password: str) -> LoginResult:
        creds = await self._d.users.get_credentials(username)
        ok = await self._verify(creds.password_hash if creds else None, password)
        if creds is None or not ok:
            log.info("login_failed")
            raise UnauthenticatedError(BAD_LOGIN)
        return await self.start_session(creds.user, self._ttl)

    async def start_session(self, user: User, ttl: timedelta) -> LoginResult:
        expires_at = self._d.clock.now() + ttl
        session = SessionRecord(id=uuid.uuid4(), user_id=user.id, expires_at=expires_at)
        await self._d.sessions.add(session)
        log.info("login_ok", user_id=str(user.id))
        return LoginResult(
            user=user,
            max_age_s=int(ttl.total_seconds()),
            session_token=self._d.tokens.session_token(session.id),
            csrf_token=self._d.tokens.csrf_token(session.id),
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
        """Create the account, or bring its password and role in line with the settings."""
        creds = await self._d.users.get_credentials(username)
        if creds is None:
            user = User(id=uuid.uuid4(), username=username, is_admin=is_admin)
            await self._d.users.add(user, self._d.hasher.hash(password))
            log.info("user_seeded", username=username)
            return
        if creds.user.is_admin == is_admin and await self._verify(creds.password_hash, password):
            return
        user = replace(creds.user, is_admin=is_admin)
        await self._d.users.update(user, self._d.hasher.hash(password))
        log.info("user_updated", username=username, is_admin=is_admin)

    async def _verify(self, password_hash: str | None, password: str) -> bool:
        """In a thread, a few at a time: a login flood must not freeze everyone else's requests."""
        async with self._hash_slots:
            return await asyncio.to_thread(self._d.hasher.verify, password_hash, password)
