"""Writes 1-2 sentence descriptions for tables, in batches, via the describe_schema role.

Precedence: config/overrides.yaml (hand-written) > cached description for the same schema hash >
LLM. Every call is metered and attributed to the index job (ChatRequest.index_job_id).
"""

import asyncio
import dataclasses
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from uuid import UUID

import structlog
import yaml

from erp_ask.domain.schema import SchemaTable
from erp_ask.indexing.card_builder import describe_column, key_columns
from erp_ask.llm.client import LLMClient
from erp_ask.llm.models_config import ModelCatalog
from erp_ask.llm.prompt_loader import load_prompt
from erp_ask.llm.replies import parse_json_object

log = structlog.get_logger()
Progress = Callable[[int], None]


def load_overrides(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {str(k): str(v).strip() for k, v in (data.get("tables") or {}).items()}


class Describer:
    def __init__(
        self,
        llm: LLMClient,
        models: ModelCatalog,
        batch_size: int = 8,
        max_columns: int = 40,
        prompt: str = "describe_table",
    ) -> None:
        self._llm = llm
        self._models = models
        self._batch = batch_size
        self._max_columns = max_columns
        self._prompt = load_prompt(prompt)

    async def describe(
        self, tables: Sequence[SchemaTable], job_id: UUID, progress: Progress | None = None
    ) -> dict[str, str]:
        """Descriptions for `tables`; a failed batch is logged and left undescribed."""
        found: dict[str, str] = {}
        batches = [tables[i : i + self._batch] for i in range(len(tables))[:: self._batch]]
        limit = asyncio.Semaphore(2)

        async def one(batch: Sequence[SchemaTable]) -> None:
            async with limit:
                try:
                    found.update(await self._describe_batch(batch, job_id))
                except Exception as exc:  # the index still builds; these tables keep labels only
                    log.warning("describe_batch_failed", error=type(exc).__name__)
                if progress:
                    progress(len(batch))

        await asyncio.gather(*(one(b) for b in batches))
        return found

    async def _describe_batch(self, batch: Sequence[SchemaTable], job_id: UUID) -> dict[str, str]:
        listing = "\n\n".join(self._table_block(t) for t in batch)
        messages = self._prompt.render(tables=listing)
        request = self._models.request("describe_schema", messages, self._prompt.version)
        reply = await self._llm.chat(dataclasses.replace(request, index_job_id=job_id))
        data: Mapping[str, object] = parse_json_object(reply.content)
        names = {t.name for t in batch}
        return {k: str(v).strip() for k, v in data.items() if k in names and str(v).strip()}

    def _table_block(self, table: SchemaTable) -> str:
        columns = key_columns(table)[: self._max_columns]
        cols = "; ".join(describe_column(c) for c in columns)
        notes = "\n".join(f"  {c.name}: {c.help}" for c in columns if c.help)
        block = f"table: {table.name}\nlabel: {table.label or '-'}\ncolumns: {cols}"
        return block + (
            f"\nfield notes (from the ERP's own documentation):\n{notes}" if notes else ""
        )
