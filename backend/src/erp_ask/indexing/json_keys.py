"""Key paths of JSON columns, read from a sample of rows.

A jsonb column declares no structure: the keys a query needs (`snapshot -> 'efficiency' ->>
'soil_loss_pct'`) exist only in the stored documents, so the catalog alone cannot show them.
Only key names and value types are kept, never values. Keys that look like data (numbers, odd or
long text, too many distinct keys at one level) collapse to `*`, so a map of ids shows as
`{* number}` and no free text reaches a card or a prompt (docs/09-security.md).
"""

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.schema import SchemaCatalog

log = structlog.get_logger()
JSON_TYPES = frozenset({"jsonb", "json"})
KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_ -]{0,39}$")  # schema-like names; anything else is `*`
MAX_KEYS_PER_LEVEL = 40  # more distinct keys than this at one level = a map of data, not fields
ARRAY_ITEMS = 5  # elements of an array looked at, per document
_KINDS = {bool: "bool", int: "number", float: "number", str: "text"}


@dataclass(frozen=True)
class JsonKeyPolicy:
    sample_rows: int = 200
    max_depth: int = 3
    max_paths: int = 60


@dataclass
class _Node:
    kinds: set[str] = field(default_factory=set)
    children: dict[str, "_Node"] = field(default_factory=dict)

    def add(self, value: object, depth: int) -> None:
        if isinstance(value, list):
            self.kinds.add("array")
            items = [v for v in value[:ARRAY_ITEMS] if isinstance(v, dict)]
        elif isinstance(value, dict):
            items = [value]
        else:
            if value is not None:
                self.kinds.add(_KINDS.get(type(value), "text"))
            return
        for item in items if depth > 0 else []:
            for k, v in item.items():
                key = k if KEY.match(str(k)) else "*"
                self.children.setdefault(key, _Node()).add(v, depth - 1)

    def merge(self, other: "_Node") -> None:
        self.kinds |= other.kinds
        for key, child in other.children.items():
            self.children.setdefault(key, _Node()).merge(child)

    def collapse(self) -> None:
        if len(self.children) > MAX_KEYS_PER_LEVEL:
            merged = _Node()
            for child in self.children.values():
                merged.merge(child)
            self.children = {"*": merged}
        for child in self.children.values():
            child.collapse()

    def paths(self, prefix: str) -> Iterator[str]:
        """`efficiency.soil_loss_pct number`; a key seen only as null has no type."""
        if prefix and (self.kinds or not self.children):
            yield f"{prefix} {'|'.join(sorted(self.kinds))}".rstrip()
        for key in sorted(self.children):
            yield from self.children[key].paths(f"{prefix}.{key}" if prefix else key)


def key_paths(documents: list[str | None], policy: JsonKeyPolicy) -> tuple[str, ...]:
    """Key paths across the sampled documents (JSON text); a top-level scalar gives none."""
    root = _Node()
    for doc in documents:
        if doc is None:
            continue
        try:
            root.add(json.loads(doc), policy.max_depth)
        except ValueError:
            continue
    root.collapse()
    return tuple(root.paths(""))[: policy.max_paths]


async def sample_json_keys(
    engine: AsyncEngine, catalog: SchemaCatalog, policy: JsonKeyPolicy
) -> dict[tuple[str, str], tuple[str, ...]]:
    """One query per table with JSON columns: the first `sample_rows` rows that hold any."""
    found: dict[tuple[str, str], tuple[str, ...]] = {}
    async with engine.connect() as conn:
        for table in catalog.tables:
            cols = [c.name for c in table.columns if c.type in JSON_TYPES]
            if not cols or table.row_estimate == 0:
                continue
            select = ", ".join(f'"{c}"::text' for c in cols)
            where = " OR ".join(f'"{c}" IS NOT NULL' for c in cols)
            sql = f'SELECT {select} FROM "{table.name}" WHERE {where} LIMIT {policy.sample_rows}'
            try:  # identifiers come from the catalog, not from users
                rows = (await conn.execute(text(sql))).all()
            except Exception:  # an odd table must not stop the index; skip its keys
                log.warning("json_keys_failed", table=table.name)
                await conn.rollback()
                continue
            for i, col in enumerate(cols):
                if paths := key_paths([r[i] for r in rows], policy):
                    found[(table.name, col)] = paths
    return found
