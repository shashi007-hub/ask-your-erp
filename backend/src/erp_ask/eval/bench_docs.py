"""Official column documentation for a benchmark subset (LiveSQLBench-large ships it per database).

Files: eval/data/external/livesqlbench-large-docs/<db>_column_meaning_base.json, keys db|Table|col
(table names differ in case from the corpus ids, so matching is case-insensitive). Downloaded once
from birdsql/livesqlbench-large-v1 on Hugging Face: column meanings only, never the questions.
"""

import json
from collections import defaultdict
from pathlib import Path

from erp_ask.settings import REPO_ROOT

DOCS = REPO_ROOT / "eval" / "data" / "external" / "livesqlbench-large-docs"
NOTE_CHARS = 200  # per column, enough for meaning + example values


def _meaning(value: object) -> str:
    if isinstance(value, dict):  # JSONB columns: overall meaning plus their fields
        fields = ", ".join(str(k) for k in (value.get("fields_meaning") or {}))
        return f"{value.get('column_meaning', '')} Fields: {fields}".strip()
    return str(value)


def column_notes(folder: Path = DOCS) -> dict[str, list[tuple[str, str]]]:
    """corpus doc id (db__table, lower case) -> [(column, meaning)] in file order."""
    notes: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for path in sorted(folder.glob("*_column_meaning_base.json")):
        for key, value in json.loads(path.read_text(encoding="utf-8")).items():
            db, table, column = key.split("|", 2)
            notes[f"{db.lower()}__{table.lower()}"].append((column, _meaning(value)[:NOTE_CHARS]))
    return dict(notes)


def notes_block(columns: list[tuple[str, str]]) -> str:
    return "\n".join(f"  {name}: {meaning}" for name, meaning in columns)


def card_columns(columns: list[tuple[str, str]], words: int = 10) -> str:
    """Card line: every column with the first words of its meaning (type prefix dropped)."""
    parts = []
    for name, meaning in columns:
        head, _, rest = meaning.partition(". ")
        text = rest if rest and head.replace(" ", "").isupper() else meaning  # "TEXT. ..." prefix
        parts.append(f"{name} ({' '.join(text.split()[:words])})")
    return "Columns: " + "; ".join(parts)
