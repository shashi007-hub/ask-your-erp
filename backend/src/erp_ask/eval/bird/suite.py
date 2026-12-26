"""BIRD Mini-Dev questions (PostgreSQL dialect, Hugging Face release) and their gold tables."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import sqlglot
from sqlglot import exp

from erp_ask.settings import REPO_ROOT

BIRD_DATA = REPO_ROOT / "eval/data/external/bird-minidev"
# 2024: the original Mini-Dev (148 simple / 250 moderate / 102 challenging), used by BIRD's
# published scores. 1024: a revised, much harder re-annotation (460 challenging), none published.
RELEASES = {
    "2024": BIRD_DATA / "unpacked/minidev/MINIDEV/mini_dev_postgresql.json",
    "1024": BIRD_DATA / "download/mini_dev_postgresql.jsonl",
}


@dataclass(frozen=True)
class BirdQuestion:
    id: int
    db_id: str
    question: str
    evidence: str
    gold_sql: str
    difficulty: str  # simple | moderate | challenging
    gold_tables: tuple[str, ...]

    def ask(self, hints: bool) -> str:
        """The question as the user would type it; BIRD's hint is appended when hints are on."""
        if hints and self.evidence.strip():
            return f"{self.question}\nHint: {self.evidence.strip()}"
        return self.question


def gold_tables(sql: str) -> tuple[str, ...]:
    root = sqlglot.parse_one(sql, read="postgres")
    ctes = {c.alias_or_name.lower() for c in root.find_all(exp.CTE)}
    names = {t.name.lower() for t in root.find_all(exp.Table) if t.name}
    return tuple(sorted(names - ctes))


def _records(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":  # 2024 release: one JSON list
        records: list[dict[str, Any]] = json.loads(text)
        return records
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def load_bird(release: str = "2024") -> list[BirdQuestion]:
    """The 2024 file lists questions 137 and 138 twice (identical): each id is kept once."""
    questions: dict[int, BirdQuestion] = {}
    for d in _records(RELEASES[release]):
        questions.setdefault(
            int(d["question_id"]),
            BirdQuestion(
                id=int(d["question_id"]),
                db_id=d["db_id"],
                question=d["question"],
                evidence=d.get("evidence") or "",
                gold_sql=d["SQL"],
                difficulty=d["difficulty"],
                gold_tables=gold_tables(d["SQL"]),
            ),
        )
    return list(questions.values())
