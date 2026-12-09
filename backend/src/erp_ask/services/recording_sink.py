"""EventSink that numbers each event, stores it (for SSE replay) and publishes it live."""

from uuid import UUID

from erp_ask.domain.questions import QuestionRepository, StoredEvent
from erp_ask.pipeline.events import PipelineEvent
from erp_ask.services.event_broker import EventBroker


class RecordingSink:
    def __init__(self, repo: QuestionRepository, broker: EventBroker) -> None:
        self._repo = repo
        self._broker = broker
        self._seq = 0
        self.events: list[StoredEvent] = []

    async def emit(self, question_id: UUID, event: PipelineEvent) -> None:
        self._seq += 1
        stored = StoredEvent(self._seq, event.type, event.data)
        self.events.append(stored)
        await self._repo.add_event(question_id, stored)
        self._broker.publish(question_id, stored)

    def last(self, kind: str) -> StoredEvent | None:
        return next((e for e in reversed(self.events) if e.type == kind), None)
