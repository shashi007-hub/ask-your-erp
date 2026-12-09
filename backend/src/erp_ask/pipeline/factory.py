"""Assembles a PipelineRunner for one config. Used by the questions service and the eval CLI."""

from dataclasses import dataclass
from uuid import UUID

from erp_ask.llm.client import LLMClient
from erp_ask.llm.models_config import ModelCatalog
from erp_ask.pipeline.config import PipelineConfig
from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import EventSink, QuestionCosts
from erp_ask.pipeline.runner import PipelineRunner, PipelineSteps
from erp_ask.pipeline.step import Step
from erp_ask.pipeline.steps.confidence_gate import ConfidenceGate
from erp_ask.pipeline.steps.execute import Execute, SqlExecutor
from erp_ask.pipeline.steps.expand_joins import ExpandJoins
from erp_ask.pipeline.steps.fetch_rules import FetchRules
from erp_ask.pipeline.steps.generate_sql import GenerateSql
from erp_ask.pipeline.steps.retrieve import RetrieveSchema
from erp_ask.pipeline.steps.summarize import Summarize
from erp_ask.pipeline.steps.validate_sql import ValidateSql
from erp_ask.services.schema_index import SchemaIndex
from erp_ask.sql.fanout import fanout_findings
from erp_ask.sql.validator import SqlPolicy


@dataclass(frozen=True)
class PipelineDeps:
    llm: LLMClient  # the metered chain
    models: ModelCatalog
    schema: SchemaIndex
    executor: SqlExecutor
    policy: SqlPolicy
    costs: QuestionCosts


def build_runner(config: PipelineConfig, deps: PipelineDeps, sink: EventSink) -> PipelineRunner:
    schema = deps.schema
    prepare: list[Step] = []
    if config.min_confidence > 0:
        prepare.append(ConfidenceGate(config.min_confidence))
    if config.join_expansion:
        prepare.append(ExpandJoins(schema.graph, schema.bridge_for, config.join_terminals))
    if config.rules or config.examples:
        prepare.append(
            FetchRules(schema.search_cards, schema.bridge_for, config.rules, config.examples)
        )
    fanout = (
        (lambda sql: fanout_findings(sql, schema.graph.children_of))
        if config.fanout_check
        else None
    )
    steps = PipelineSteps(
        retrieve=RetrieveSchema(deps.schema.retriever(config)),
        generate=GenerateSql(deps.llm, deps.models, config.max_schema_tokens, config.sql_prompt),
        validate=ValidateSql(deps.policy, config.restrict_tables),
        execute=Execute(deps.executor, fanout),
        summarize=Summarize(deps.llm, deps.models),
        prepare=tuple(prepare),
    )
    return PipelineRunner(steps, sink, deps.costs, config.max_retries)


async def run_question(
    deps: PipelineDeps, config: PipelineConfig, ctx: QuestionContext, sink: EventSink
) -> str:
    """Run one question end to end; returns answered | refused | failed."""
    return await build_runner(config, deps, sink).run(ctx)


def new_context(question_id: UUID, question: str) -> QuestionContext:
    return QuestionContext(question_id=question_id, question=question)
