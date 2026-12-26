"""Bounded distinct samples for code-like columns (state, move_type, usage, ...).

Narrow on purpose (config/indexing.yaml): only short lowercase codes from low-cardinality text
columns whose names are not on the deny-list. Names, emails, notes and the like never qualify.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

import structlog
import yaml
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.schema import SchemaCatalog, SchemaTable
from erp_ask.indexing.json_keys import JsonKeyPolicy

log = structlog.get_logger()


@dataclass(frozen=True)
class SamplePolicy:
    max_distinct: int
    value_pattern: re.Pattern[str]
    column_types: frozenset[str]
    deny_columns: re.Pattern[str]
    json: JsonKeyPolicy = field(default_factory=JsonKeyPolicy)  # JSON key paths (json_keys.py)

    @classmethod
    def load(cls, path: Path) -> "SamplePolicy":
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
        data = config["samples"]
        return cls(
            max_distinct=int(data["max_distinct"]),
            value_pattern=re.compile(data["value_pattern"]),
            column_types=frozenset(data["column_types"]),
            deny_columns=re.compile(data["deny_columns"]),
            json=JsonKeyPolicy(**{k: int(v) for k, v in (config.get("json_keys") or {}).items()}),
        )

    def candidates(self, table: SchemaTable) -> list[str]:
        if table.row_estimate == 0:
            return []
        return [
            c.name
            for c in table.columns
            if c.type in self.column_types and not self.deny_columns.search(c.name)
        ]


async def sample_values(
    engine: AsyncEngine, catalog: SchemaCatalog, policy: SamplePolicy
) -> dict[tuple[str, str], tuple[str, ...]]:
    """One query per table: up to max_distinct + 1 distinct values of each candidate column."""
    found: dict[tuple[str, str], tuple[str, ...]] = {}
    limit = policy.max_distinct + 1
    async with engine.connect() as conn:
        for table in catalog.tables:
            columns = policy.candidates(table)
            if not columns:
                continue
            parts = ", ".join(
                f'ARRAY(SELECT DISTINCT "{c}"::text FROM "{table.name}" '
                f'WHERE "{c}" IS NOT NULL LIMIT {limit})'
                for c in columns
            )  # identifiers come from the catalog, not from users
            try:
                row = (await conn.execute(text(f"SELECT {parts}"))).one()
            except Exception:  # an odd table must not stop the index; skip its samples
                log.warning("sample_failed", table=table.name)
                await conn.rollback()
                continue
            for column, values in zip(columns, row, strict=True):
                if _is_code_list(values, policy):
                    found[(table.name, column)] = tuple(sorted(values))
    return found


def _is_code_list(values: list[str], policy: SamplePolicy) -> bool:
    return 0 < len(values) <= policy.max_distinct and all(
        policy.value_pattern.match(v) for v in values
    )
