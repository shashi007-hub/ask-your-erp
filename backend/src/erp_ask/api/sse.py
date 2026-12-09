"""Server-Sent Events framing for question events."""

import json
from collections.abc import AsyncIterator

from erp_ask.domain.questions import StoredEvent


def sse_frame(event: StoredEvent | None) -> str:
    if event is None:
        return ": ping\n\n"  # comment line keeps proxies from closing an idle stream
    data = json.dumps(event.data, ensure_ascii=False, default=str)
    event_id = f"id: {event.seq}\n" if event.seq > 0 else ""
    return f"{event_id}event: {event.type}\ndata: {data}\n\n"


async def sse_stream(events: AsyncIterator[StoredEvent | None]) -> AsyncIterator[str]:
    async for event in events:
        yield sse_frame(event)
