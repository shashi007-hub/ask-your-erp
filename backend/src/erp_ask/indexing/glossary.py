"""Business rules and verified example queries (config/glossary.yaml) as searchable cards.

A rule card's text is the rule itself; an example card's text is its question and its SQL is kept
in `description`. Both are written by people and checked against the ERP (see make eval-glossary).
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from erp_ask.domain.cards import Card


@dataclass(frozen=True)
class Glossary:
    rules: list[Card]
    examples: list[Card]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:80]


def _hash(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:16]


def load_glossary(path: Path) -> Glossary:
    if not path.exists():
        return Glossary([], [])
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    rules = [
        Card("glossary", r["key"], " ".join(r["text"].split()), " ".join(r["text"].split()),
             "override", _hash(r["key"], r["text"]))
        for r in data.get("rules") or []
    ]  # fmt: skip
    examples = [
        Card("example", _slug(e["question"]), e["question"].strip(), e["sql"].strip(), "override",
             _hash(e["question"], e["sql"]))
        for e in data.get("examples") or []
    ]  # fmt: skip
    return Glossary(rules, examples)
