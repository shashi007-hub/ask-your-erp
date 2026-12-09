"""Turns the result into two or three plain sentences plus the assumptions the query made."""

import json

from erp_ask.llm.client import LLMClient
from erp_ask.llm.models_config import ModelCatalog
from erp_ask.llm.prompt_loader import PromptTemplate, load_prompt
from erp_ask.llm.replies import parse_summary_reply
from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import Stage
from erp_ask.pipeline.json_cells import json_cell

ROWS_SHOWN = 30


class Summarize:
    stage: Stage = "summarizing"

    def __init__(self, llm: LLMClient, models: ModelCatalog) -> None:
        self._llm = llm
        self._models = models
        self._prompt: PromptTemplate = load_prompt("summarize")

    async def run(self, ctx: QuestionContext) -> None:
        result, validated = ctx.result, ctx.validated
        if result is None or validated is None:
            return
        rows = "\n".join(
            json.dumps([json_cell(v) for v in row], ensure_ascii=False, default=str)
            for row in result.rows[:ROWS_SHOWN]
        )
        messages = self._prompt.render(
            question=ctx.question,
            sql=validated.sql,
            row_count=str(result.row_count),
            truncated=" (truncated, more exist)" if result.truncated else "",
            columns=", ".join(result.columns),
            rows=rows or "(none)",
        )
        request = self._models.request("summarize", messages, self._prompt.version, ctx.question_id)
        ctx.summary, ctx.assumptions = parse_summary_reply((await self._llm.chat(request)).content)
