"""In-process pub/sub for live question events. Stored events (for replay) live in the DB."""

import asyncio
from collections import defaultdict
from uuid import UUID

from erp_ask.domain.questions import StoredEvent


class EventBroker:
    def __init__(self) -> None:
        self._subscribers: dict[UUID, set[asyncio.Queue[StoredEvent]]] = defaultdict(set)

    def subscribe(self, question_id: UUID) -> asyncio.Queue[StoredEvent]:
        queue: asyncio.Queue[StoredEvent] = asyncio.Queue()
        self._subscribers[question_id].add(queue)
        return queue

    def unsubscribe(self, question_id: UUID, queue: asyncio.Queue[StoredEvent]) -> None:
        subscribers = self._subscribers.get(question_id)
        if subscribers is not None:
            subscribers.discard(queue)
            if not subscribers:
                del self._subscribers[question_id]

    def publish(self, question_id: UUID, event: StoredEvent) -> None:
        for queue in self._subscribers.get(question_id, ()):
            queue.put_nowait(event)
