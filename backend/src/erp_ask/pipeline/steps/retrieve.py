from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import Stage
from erp_ask.retrieval.base import SchemaRetriever


class RetrieveSchema:
    stage: Stage = "retrieving"

    def __init__(self, retriever: SchemaRetriever) -> None:
        self._retriever = retriever

    async def run(self, ctx: QuestionContext) -> None:
        ctx.tables = await self._retriever.retrieve(ctx.question, ctx.question_id)
