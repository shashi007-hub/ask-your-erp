"""Double-submit CSRF check: header must equal the cookie AND the token bound to the session."""

import hmac
from uuid import UUID

from erp_ask.auth.tokens import SessionTokens
from erp_ask.domain.errors import CsrfFailedError


def check_csrf(
    tokens: SessionTokens, session_id: UUID, cookie: str | None, header: str | None
) -> None:
    expected = tokens.csrf_token(session_id)
    if not cookie or not header:
        raise CsrfFailedError("Missing CSRF token.")
    if not (hmac.compare_digest(header, cookie) and hmac.compare_digest(header, expected)):
        raise CsrfFailedError("Invalid CSRF token.")
