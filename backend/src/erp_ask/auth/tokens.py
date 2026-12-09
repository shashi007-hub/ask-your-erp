"""Signed tokens derived from a session id.

session cookie: "<session uuid hex>.<hmac>"  — server also checks the sessions table.
csrf token:     hmac(secret, "csrf:" + session id) — bound to the session, sent back in a header.
"""

import base64
import hashlib
import hmac
from uuid import UUID


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


class SessionTokens:
    def __init__(self, secret: str) -> None:
        if len(secret) < 32:
            raise ValueError("SESSION_SECRET must be at least 32 characters")
        self._key = secret.encode()

    def _mac(self, purpose: str, session_id: UUID) -> str:
        msg = f"{purpose}:{session_id.hex}".encode()
        return _b64(hmac.new(self._key, msg, hashlib.sha256).digest())

    def session_token(self, session_id: UUID) -> str:
        return f"{session_id.hex}.{self._mac('session', session_id)}"

    def parse_session_token(self, token: str) -> UUID | None:
        """Return the session id if the signature is valid, else None."""
        raw_id, _, signature = token.partition(".")
        try:
            session_id = UUID(hex=raw_id)
        except ValueError:
            return None
        expected = self._mac("session", session_id)
        return session_id if hmac.compare_digest(signature, expected) else None

    def csrf_token(self, session_id: UUID) -> str:
        return self._mac("csrf", session_id)
