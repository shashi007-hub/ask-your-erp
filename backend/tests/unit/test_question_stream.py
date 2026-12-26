from typing import cast
from uuid import UUID, uuid4

from erp_ask.domain.questions import StoredEvent
from erp_ask.services.event_broker import EventBroker
from erp_ask.services.question_stream import question_events
from erp_ask.services.questions import QuestionService

STAGE = StoredEvent(1, "stage", {"stage": "retrieving"})
DONE = StoredEvent(2, "done", {"status": "answered"})


class FakeQuestions:
    """One question with its first event stored; `running` is what the server knows about it."""

    def __init__(self, running: bool) -> None:
        self.running = running

    async def get(self, *_: UUID) -> None: ...

    async def stored_events(self, *_: object) -> list[StoredEvent]:
        return [STAGE]

    def is_running(self, _: UUID) -> bool:
        return self.running


async def test_a_question_that_ends_during_the_replay_is_not_reported_as_failed() -> None:
    questions, broker, qid = FakeQuestions(running=True), EventBroker(), uuid4()
    seen = []
    async for event in question_events(
        cast(QuestionService, questions), broker, (uuid4(), qid), after_seq=0
    ):
        seen.append(event)
        if event == STAGE:
            broker.publish(qid, DONE)
            questions.running = False
    assert seen == [STAGE, DONE]


async def test_a_question_lost_in_a_restart_ends_as_failed() -> None:
    questions = cast(QuestionService, FakeQuestions(running=False))
    seen = [e async for e in question_events(questions, EventBroker(), (uuid4(), uuid4()), 0)]
    assert [e.type for e in seen if e] == ["stage", "error", "done"]
    assert seen[-1] and seen[-1].data == {"status": "failed"}
