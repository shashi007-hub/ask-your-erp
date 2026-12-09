"""The ERP schema as the pipeline sees it: tables, columns and foreign-key references."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SchemaColumn:
    name: str
    type: str
    references: str | None = None  # target table of a foreign key
    label: str | None = None  # the database column comment (Odoo: the field's label)
    samples: tuple[str, ...] = ()  # code-like distinct values, e.g. draft|sale|cancel
    help: str | None = None  # the ERP's own field documentation, when it keeps one (Odoo: help)


@dataclass(frozen=True)
class SchemaTable:
    name: str
    columns: tuple[SchemaColumn, ...]
    label: str | None = None  # the database table comment (Odoo: the model's description)
    row_estimate: int = -1  # pg_class.reltuples; -1 = never analysed

    def as_prompt(self) -> str:
        """Compact DDL-like line: `sale_order(id integer, partner_id integer -> res_partner)`."""
        cols = ", ".join(
            f"{c.name} {c.type}" + (f" -> {c.references}" if c.references else "")
            for c in self.columns
        )
        return f"{self.name}({cols})"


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
