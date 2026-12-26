"""Wiring for the schema index: card store, retrievers, rerankers, describer, rebuild jobs."""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.ports import Embedder, LlmCallRepository
from erp_ask.indexing.describer import Describer, load_overrides
from erp_ask.indexing.glossary import load_glossary
from erp_ask.indexing.indexer import Indexer, IndexerDeps
from erp_ask.indexing.sampler import SamplePolicy
from erp_ask.llm.client import LLMClient
from erp_ask.llm.models_config import ModelCatalog
from erp_ask.local_models.llamacpp_scorer import LlamaCppScorer
from erp_ask.local_models.reranker import BgeReranker
from erp_ask.local_models.score_cache import ScoreCache
from erp_ask.persistence.repositories.cards import PgVectorCardStore
from erp_ask.pipeline.config import load_pipeline_configs
from erp_ask.retrieval.llm_reranker import LlmReranker
from erp_ask.services.index_jobs import IndexJobs
from erp_ask.services.schema_index import SchemaIndex, SchemaIndexDeps
from erp_ask.settings import Settings


@dataclass(frozen=True)
class IndexParts:
    schema: SchemaIndex
    store: PgVectorCardStore
    jobs: IndexJobs
    embedder: Embedder


def build_index_parts(
    settings: Settings,
    erp_db: AsyncEngine,
    app_db: AsyncEngine,
    llm: LLMClient,
    models: ModelCatalog,
    embedder: Embedder,
    calls: LlmCallRepository,
) -> IndexParts:
    store = PgVectorCardStore(app_db)
    samples = SamplePolicy.load(settings.indexing_config)
    cache = ScoreCache(settings.rerank_cache) if settings.rerank_cache else None
    scorer = LlamaCppScorer(settings.reranker_url) if settings.reranker_url else None
    bge = BgeReranker(models.reranker_model, cache, scorer)
    rerankers = {"bge": bge, "llm": LlmReranker(llm, models)}
    # Only the dense_names pipelines search table names; others embed them on first use, if ever.
    default = load_pipeline_configs(settings.pipeline_config_dir)[settings.default_pipeline]
    warm_names = default.retrieval == "dense_names"
    schema = SchemaIndex(
        SchemaIndexDeps(erp_db, embedder, store, samples, rerankers, warm_names)  # type: ignore[arg-type]
    )
    describer = Describer(llm, models, prompt=settings.describe_prompt)
    indexer = Indexer(
        IndexerDeps(
            erp_db,
            store,
            embedder,
            describer,
            samples,
            load_overrides(settings.overrides_config),
            load_glossary(settings.glossary_config),
        )
    )
    return IndexParts(schema, store, IndexJobs(indexer, calls, schema.reload_cards), embedder)
