"""The ERP schema as the pipeline sees it: tables, columns and foreign-key references."""

import re
from dataclasses import dataclass
from typing import Any

_PLAIN = re.compile(r"^[a-z_][a-z0-9_]*$")


def quote_ident(name: str) -> str:
    """`sale_order` as is; `"DataFlow"` or `"School Name"` quoted, as the SQL must write them."""
    return name if _PLAIN.match(name) else '"' + name.replace('"', '""') + '"'


@dataclass(frozen=True)
class SchemaColumn:
    name: str
    type: str
    references: str | None = None  # target table of a foreign key
    label: str | None = None  # the database column comment (Odoo: the field's label)
    samples: tuple[str, ...] = ()  # code-like distinct values, e.g. draft|sale|cancel
    help: str | None = None  # the ERP's own field documentation, when it keeps one (Odoo: help)
    ref_column: str = "id"  # column the foreign key points at (Odoo: always id)
    json_keys: tuple[str, ...] = ()  # JSON column: sampled "efficiency.soil_loss_pct number" paths

    @property
    def target(self) -> str:
        """`res_partner`, or `panel_models.modkey` when the key is not the usual `id`."""
        ref = quote_ident(self.references or "")
        return ref if self.ref_column == "id" else f"{ref}.{quote_ident(self.ref_column)}"

    def json_shape(self, types: bool = True) -> str:
        """`{efficiency {eff_loss_pct number, soil_loss_pct number}, grid {...}}`, or ''."""
        return _render(_tree(self.json_keys), types) if self.json_keys else ""

    def prompt_type(self) -> str:
        """`numeric`, or `jsonb {efficiency {soil_loss_pct number}}` for a JSON column."""
        return f"{self.type} {self.json_shape()}" if self.json_keys else self.type


def _tree(paths: tuple[str, ...]) -> dict[str, Any]:
    root: dict[str, Any] = {}
    for path in paths:
        keys, _, kind = path.partition(" ")
        node = root
        for key in keys.split("."):
            node = node.setdefault(key, {})
        node[""] = kind  # "" holds the value type; keys never are empty
    return root


def _render(node: dict[str, Any], types: bool) -> str:
    parts = []
    for key, child in node.items():
        if key:
            kind = child.get("", "") if types else ""
            inner = _render(child, types) if set(child) - {""} else ""
            parts.append(" ".join(x for x in (key, kind, inner) if x))
    return "{" + ", ".join(parts) + "}"


@dataclass(frozen=True)
class SchemaTable:
    name: str
    columns: tuple[SchemaColumn, ...]
    label: str | None = None  # the database table comment (Odoo: the model's description)
    row_estimate: int = -1  # pg_class.reltuples; -1 = never analysed

    def as_prompt(self) -> str:
        """Compact DDL-like line: `sale_order(id integer, partner_id integer -> res_partner)`."""
        cols = ", ".join(
            f"{quote_ident(c.name)} {c.prompt_type()}" + (f" -> {c.target}" if c.references else "")
            for c in self.columns
        )
        return f"{quote_ident(self.name)}({cols})"


@dataclass(frozen=True)
class SchemaCatalog:
    tables: tuple[SchemaTable, ...]

    def get(self, name: str) -> SchemaTable | None:
        return next((t for t in self.tables if t.name == name), None)

    def names(self) -> list[str]:
        return [t.name for t in self.tables]


@dataclass(frozen=True)
class ScoredTable:
    table: SchemaTable
    score: float
    reason: str = "retrieved"  # retrieved | bridge (P3)
    prompt: str | None = None  # richer rendering from a card; None = plain DDL line

    def as_prompt(self) -> str:
        return self.prompt or self.table.as_prompt()
