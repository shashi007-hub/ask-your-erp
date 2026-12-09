"""BIRD Mini-Dev questions (PostgreSQL dialect, Hugging Face release) and their gold tables."""

import json
from dataclasses import dataclass
from pathlib import Path

import sqlglot
from sqlglot import exp

from erp_ask.settings import REPO_ROOT

QUESTIONS = REPO_ROOT / "eval/data/external/bird-minidev/download/mini_dev_postgresql.jsonl"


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


def load_bird(path: Path = QUESTIONS) -> list[BirdQuestion]:
    questions = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        questions.append(
            BirdQuestion(
                id=int(d["question_id"]),
                db_id=d["db_id"],
                question=d["question"],
                evidence=d.get("evidence") or "",
                gold_sql=d["SQL"],
                difficulty=d["difficulty"],
                gold_tables=gold_tables(d["SQL"]),
            )
        )
    return questions
