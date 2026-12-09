"""Pipeline configs (config/pipelines/*.yaml): an ablation row is just a different file."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

Retrieval = Literal["full_schema", "dense_names", "dense_cards", "lexical", "hybrid"]
RerankerKind = Literal["none", "bge", "llm"]
CARD_RETRIEVALS = frozenset({"dense_cards", "lexical", "hybrid"})


class PipelineConfig(BaseModel, frozen=True):
    name: str
    retrieval: Retrieval = "dense_names"
    reranker: RerankerKind = "none"
    candidates: int = Field(40, ge=1, le=100)  # fused pool the reranker chooses from
    top_k: int = Field(15, ge=1, le=15)  # hard cap on tables the SQL writer sees
    restrict_tables: bool = False  # validator rejects tables outside the retrieved set
    join_expansion: bool = False  # P3: bridge tables + exact join conditions from the FK graph
    join_terminals: int = Field(5, ge=2, le=15)  # best-ranked tables the join tree connects
    rules: int = Field(0, ge=0, le=10)  # P3: glossary rules in the prompt
    examples: int = Field(0, ge=0, le=5)  # P3: verified examples in the prompt
    min_confidence: float = Field(0.0, ge=0.0, le=1.0)  # P3: refuse below this reranker score
    fanout_check: bool = False  # P3: flag double counting (feeds a sanity retry)
    max_schema_tokens: int = 200_000  # guard; the models take 1M tokens (Sarvam, 2026-12-07)
    max_retries: int = 2
    sql_prompt: str = "generate_sql"  # llm/prompts/<name>.md; generate_sql_generic for non-Odoo DBs


def load_pipeline_configs(directory: Path) -> dict[str, PipelineConfig]:
    configs: dict[str, PipelineConfig] = {}
    for path in sorted(directory.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        configs[path.stem] = PipelineConfig(name=path.stem, **data)
    return configs
