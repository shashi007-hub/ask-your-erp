"""ASGI middleware: refuses request bodies over a small cap, before login and before parsing.

Every body this API accepts is a short JSON object; without a cap one anonymous request could
fill the server's memory. Counts bytes as they arrive, so a missing Content-Length is no way round.
"""

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from erp_ask.api.errors import error_response

MAX_BODY_BYTES = 64 * 1024


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int = MAX_BODY_BYTES) -> None:
        self._app = app
        self._max = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        body = await self._read(receive) if _may_have_body(scope) else []
        if body is None:
            response = error_response("payload_too_large", "The request is too large.")
            await response(scope, receive, send)
            return

        async def replay() -> Message:
            return body.pop(0) if body else await receive()

        await self._app(scope, replay, send)

    async def _read(self, receive: Receive) -> list[Message] | None:
        """All body messages, or None once they exceed the cap."""
        messages: list[Message] = []
        size = 0
        while True:
            message = await receive()
            messages.append(message)
            size += len(message.get("body", b""))
            if size > self._max:
                return None
            if message["type"] != "http.request" or not message.get("more_body", False):
                return messages


def _may_have_body(scope: Scope) -> bool:
    names = {name for name, _ in scope.get("headers", [])}
    return b"content-length" in names or b"transfer-encoding" in names
