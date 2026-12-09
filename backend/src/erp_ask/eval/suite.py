"""Eval suites: questions with gold SQL and gold tables (eval/data/*.jsonl)."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from erp_ask.settings import REPO_ROOT

Split = Literal["dev", "test", "all"]
SUITES = {"own-erp": REPO_ROOT / "eval" / "data" / "own_erp.jsonl"}


@dataclass(frozen=True)
class EvalQuestion:
    id: str
    question: str
    gold_sql: str | None
    gold_tables: tuple[str, ...]
    domain: str
    answerable: bool
    order_matters: bool
    split: str


def load_suite(name: str, split: Split = "all", path: Path | None = None) -> list[EvalQuestion]:
    source = path or SUITES[name]
    questions = []
    for line in source.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        data = json.loads(line)
        data["gold_tables"] = tuple(data["gold_tables"])
        questions.append(EvalQuestion(**data))
    return [q for q in questions if split == "all" or q.split == split]
