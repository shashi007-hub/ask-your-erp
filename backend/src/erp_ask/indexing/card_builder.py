"""Builds the card text and schema hash for each table. Pure functions, no I/O."""

import hashlib
import re

from erp_ask.domain.schema import SchemaColumn, SchemaTable, quote_ident

# Bookkeeping columns every Odoo table has; they say nothing about what the table is for.
NOISE = re.compile(
    r"^(id|create_uid|create_date|write_uid|write_date|message_.*|activity_.*|website_message_ids"
    r"|has_message|access_url|access_warning|display_name)$"
)
MAX_CARD_COLUMNS = 25


def schema_hash(table: SchemaTable) -> str:
    """Stable fingerprint of the table's structure (names, types, references, labels)."""
    parts = [table.name, table.label or ""] + [
        f"{c.name}:{c.type}:{c.references or ''}:{c.label or ''}:{c.help or ''}"
        + (f":{'|'.join(c.json_keys)}" if c.json_keys else "")
        for c in table.columns
    ]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:16]


def key_columns(table: SchemaTable) -> list[SchemaColumn]:
    """Most telling columns first: references, code lists, then labelled ones."""
    useful = [c for c in table.columns if not NOISE.match(c.name)]
    ranked = sorted(
        useful, key=lambda c: (not c.references, not c.samples, not c.label, not c.json_keys)
    )
    return ranked[:MAX_CARD_COLUMNS]


def describe_column(c: SchemaColumn) -> str:
    details = [d for d in (c.label, f"-> {c.references}" if c.references else None) if d]
    if c.samples:
        details.append("|".join(c.samples))
    if c.json_keys:
        details.append(f"keys {c.json_shape(types=False)}")
    return f"{c.name} ({', '.join(details)})" if details else c.name


def card_text(table: SchemaTable, description: str) -> str:
    title = f"TABLE {table.name}" + (f" — {table.label}" if table.label else "")
    words = table.name.replace("_", " ")
    related = sorted(
        {c.references for c in table.columns if c.references and not NOISE.match(c.name)}
        - {table.name}
    )
    lines = [title, f"{description} ({words})" if description else words]
    lines.append("Columns: " + ", ".join(describe_column(c) for c in key_columns(table)))
    if related:
        lines.append("Related: " + ", ".join(related[:15]))
    return "\n".join(lines)


def prompt_text(table: SchemaTable, description: str) -> str:
    """What the SQL writer sees for a card-retrieved table: DDL plus meaning and code values."""
    cols = ", ".join(
        f"{quote_ident(c.name)} {c.prompt_type()}"
        + (f" -> {c.target}" if c.references else "")
        + (f" [{'|'.join(c.samples)}]" if c.samples else "")
        for c in table.columns
    )
    header = f"-- {table.label or table.name}: {description}" if description else ""
    return f"{header}\n{quote_ident(table.name)}({cols})".strip()
