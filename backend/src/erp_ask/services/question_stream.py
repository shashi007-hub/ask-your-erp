"""SSE source for one question: stored events first (replay), then live ones, until `done`."""

import asyncio
from collections.abc import AsyncIterator
from uuid import UUID

from erp_ask.domain.questions import StoredEvent
from erp_ask.services.event_broker import EventBroker
from erp_ask.services.questions import QuestionService

HEARTBEAT_S = 15.0
ORPHAN = StoredEvent(
    0, "error", {"code": "interrupted", "message": "The server restarted.", "stage": None}
)


async def question_events(
    service: QuestionService, broker: EventBroker, ids: tuple[UUID, UUID], after_seq: int
) -> AsyncIterator[StoredEvent | None]:
    """Yields events; None means 'send a heartbeat'. `ids` is (user_id, question_id)."""
    user_id, question_id = ids
    await service.get(user_id, question_id)  # 404 for someone else's question
    queue = broker.subscribe(question_id)  # subscribe first: nothing published is missed
    try:
        last = after_seq
        # Checked before reading: one that ends during the replay is in the queue, not an orphan.
        running = service.is_running(question_id)
        for event in await service.stored_events(question_id, after_seq):
            yield event
            last = event.seq
            if event.type == "done":
                return
        if not running:  # finished elsewhere or orphaned by a restart
            yield ORPHAN
            yield StoredEvent(0, "done", {"status": "failed"})
            return
        async for live in _live(queue, last):
            yield live
            if live is not None and live.type == "done":
                return
    finally:
        broker.unsubscribe(question_id, queue)


async def _live(queue: asyncio.Queue[StoredEvent], last: int) -> AsyncIterator[StoredEvent | None]:
    while True:
        try:
            event = await asyncio.wait_for(queue.get(), timeout=HEARTBEAT_S)
        except TimeoutError:
            yield None
            continue
        if event.seq > last:
            last = event.seq
            yield event
