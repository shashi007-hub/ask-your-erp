import uuid
from collections.abc import Callable

from erp_ask.domain.errors import SqlExecutionError
from erp_ask.domain.results import ResultSet
from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import PipelineEvent
from erp_ask.pipeline.runner import PipelineRunner, PipelineSteps
from erp_ask.sql.sanity import check
from erp_ask.sql.validator import SqlPolicy, validate


class Sink:
    def __init__(self) -> None:
        self.events: list[PipelineEvent] = []

    async def emit(self, question_id: uuid.UUID, event: PipelineEvent) -> None:
        self.events.append(event)

    def types(self) -> list[str]:
        return [e.type for e in self.events]


class Costs:
    async def for_question(self, question_id: uuid.UUID) -> tuple[float, int, int]:
        return 0.01, 100, 20


class FakeStep:
    def __init__(self, stage: str, action: Callable[[QuestionContext], None]) -> None:
        self.stage = stage
        self._action = action

    async def run(self, ctx: QuestionContext) -> None:
        self._action(ctx)


def make_runner(
    sqls: list[str | None], fail_first_executions: int = 0
) -> tuple[PipelineRunner, Sink]:
    sink, failures = Sink(), [fail_first_executions]

    def generate(ctx: QuestionContext) -> None:
        sql = sqls[min(ctx.attempt, len(sqls)) - 1]
        ctx.sql, ctx.refusal = (sql, None) if sql else (None, "No table holds salaries")

    def execute(ctx: QuestionContext) -> None:
        if failures[0] > 0:
            failures[0] -= 1
            raise SqlExecutionError('column "x" does not exist')
        ctx.result = ResultSet(("n",), ((3,),), truncated=False, elapsed_ms=1)
        ctx.sanity = check(ctx.result)

    def set_validated(ctx: QuestionContext) -> None:
        ctx.validated = validate(ctx.sql or "", SqlPolicy(1000))

    steps = PipelineSteps(
        retrieve=FakeStep("retrieving", lambda ctx: None),
        generate=FakeStep("generating", generate),
        validate=FakeStep("validating", set_validated),
        execute=FakeStep("executing", execute),
        summarize=FakeStep("summarizing", lambda ctx: setattr(ctx, "summary", "There are 3.")),
    )
    return PipelineRunner(steps, sink, Costs(), max_retries=2), sink


def ctx() -> QuestionContext:
    return QuestionContext(uuid.uuid4(), "How many orders?")


async def test_answers_and_emits_events_in_order() -> None:
    runner, sink = make_runner(["SELECT count(*) n FROM sale_order"])
    assert await runner.run(ctx()) == "answered"
    assert sink.types() == [
        "stage", "retrieval", "stage", "sql", "stage", "stage", "result", "stage", "answer", "done",
    ]  # fmt: skip
    assert sink.events[-2].data["summary"] == "There are 3."


async def test_retries_with_the_error_then_answers() -> None:
    runner, sink = make_runner(["DELETE FROM sale_order", "SELECT 1 n"])
    context = ctx()
    assert await runner.run(context) == "answered"
    retry = next(e for e in sink.events if e.type == "retry")
    assert "Only SELECT" in str(retry.data["reason"])
    assert context.previous_sql == "DELETE FROM sale_order" and context.attempt == 2


async def test_gives_up_after_max_retries() -> None:
    runner, sink = make_runner(["SELECT 1 n"], fail_first_executions=5)
    assert await runner.run(ctx()) == "failed"
    assert sink.types().count("retry") == 2
    assert sink.events[-2].data["code"] == "sql_error"


async def test_refusal_skips_sql_and_summary() -> None:
    runner, sink = make_runner([None])
    assert await runner.run(ctx()) == "refused"
    assert "sql" not in sink.types()
    assert sink.events[-2].data["summary"] == "No table holds salaries"
