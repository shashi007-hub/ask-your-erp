"""Asks the SQL writer for one query over the retrieved tables; retries carry the failure back."""

from erp_ask.domain.errors import PromptTooLargeError
from erp_ask.llm.client import LLMClient
from erp_ask.llm.models_config import ModelCatalog
from erp_ask.llm.prompt_loader import PromptTemplate, load_prompt
from erp_ask.llm.replies import parse_sql_reply
from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import Stage

CHARS_PER_TOKEN = 4


class GenerateSql:
    stage: Stage = "generating"

    def __init__(
        self,
        llm: LLMClient,
        models: ModelCatalog,
        max_schema_tokens: int,
        prompt: str = "generate_sql",
    ) -> None:
        self._llm = llm
        self._models = models
        self._max_schema_chars = max_schema_tokens * CHARS_PER_TOKEN
        self._prompt: PromptTemplate = load_prompt(prompt)

    async def run(self, ctx: QuestionContext) -> None:
        schema = "\n".join(scored.as_prompt() for scored in ctx.tables) + extra_context(ctx)
        if len(schema) > self._max_schema_chars:
            raise PromptTooLargeError(
                f"The schema for {len(ctx.tables)} tables is too large for one prompt"
            )
        messages = self._prompt.render(schema=schema, question=ctx.question, feedback=feedback(ctx))
        request = self._models.request(
            self._models.sql_role(ctx.attempt), messages, self._prompt.version, ctx.question_id
        )
        reply = parse_sql_reply((await self._llm.chat(request)).content)
        ctx.sql, ctx.refusal = reply.sql, reply.refusal


def feedback(ctx: QuestionContext) -> str:
    if ctx.hint is None:
        return ""
    previous = ctx.previous_sql or "(no SQL)"
    return (
        f"\nYour previous attempt:\n```sql\n{previous}\n```\n"
        f"It did not work: {ctx.hint}\nWrite a corrected query."
    )


_SECTIONS = {k: load_prompt(f"sql_context_{k}") for k in ("joins", "rules", "examples")}


def _section(kind: str, items: list[str]) -> str:
    return _SECTIONS[kind].render(items="\n".join(items))[0].content if items else ""


def extra_context(ctx: QuestionContext) -> str:
    """Join paths, rules and examples after the schema; empty (prompt unchanged) when off."""
    parts = [
        _section("joins", [f"- {e.condition}" for e in ctx.joins]),
        _section("rules", [f"- {r.text}" for r in ctx.rules]),
        _section("examples", [f"Q: {e.text}\n```sql\n{e.description}\n```" for e in ctx.examples]),
    ]
    return "".join(f"\n\n{p}" for p in parts if p)
