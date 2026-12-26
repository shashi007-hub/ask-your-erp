"""LiveSQLBench-large-v1 read-only tasks ("Query" category): public questions merged with the
gold SQL that BIRD sends by email (docs: eval/results/livesqlbench-large-e2e.md).

Management tasks (INSERT/UPDATE/DDL) are left out: the system refuses writes by design.
"""

import ast
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import sqlglot
from sqlglot import exp

from erp_ask.settings import REPO_ROOT

LSB_DATA = REPO_ROOT / "eval/data/external/livesqlbench-large"
PUBLIC = LSB_DATA / "hf/livesqlbench_large_v1_data.jsonl"
GOLD = LSB_DATA / "gt/livesqlbench_large_v1_gt.jsonl"


@dataclass(frozen=True)
class LsbTask:
    id: str
    db_id: str
    question: str
    gold_sqls: tuple[str, ...]  # run in order; the last statement's rows are compared
    order: bool  # row order matters (official `conditions.order`)
    knowledge_ids: tuple[int, ...]  # KB entries the task needs (oracle; not given to the app)
    gold_tables: tuple[str, ...]


def as_list(value: Any) -> list[Any]:
    """Fields arrive as JSON lists, Python-literal strings ("[...]", "{...}") or plain values."""
    if isinstance(value, str):
        text = value.strip()
        if text[:1] in "[{":
            try:
                value = json.loads(text)
            except json.JSONDecodeError:
                value = ast.literal_eval(text)
        else:
            return [value] if text else []
    return list(value) if isinstance(value, list | tuple) else [value]


def gold_tables(sqls: tuple[str, ...]) -> tuple[str, ...]:
    names: set[str] = set()
    for sql in sqls:
        try:
            root = sqlglot.parse_one(sql, read="postgres")
        except sqlglot.errors.ParseError:
            continue
        ctes = {c.alias_or_name.lower() for c in root.find_all(exp.CTE)}
        names |= {t.name.lower() for t in root.find_all(exp.Table) if t.name} - ctes
    return tuple(sorted(names))


def _conditions(raw: Any) -> dict[str, Any]:
    found = as_list(raw)
    return found[0] if found and isinstance(found[0], dict) else {}


def load_tasks(public: Path = PUBLIC, gold: Path = GOLD) -> list[LsbTask]:
    truth = {}
    for line in gold.read_text(encoding="utf-8").splitlines():
        if line.strip():
            record = json.loads(line)
            truth[record["instance_id"]] = record
    tasks = []
    for line in public.read_text(encoding="utf-8").splitlines():
        task = json.loads(line) if line.strip() else {}
        if task.get("category") != "Query" or task.get("instance_id") not in truth:
            continue
        gt = truth[task["instance_id"]]
        sqls = tuple(str(s) for s in as_list(gt.get("sol_sql")) if str(s).strip())
        tasks.append(
            LsbTask(
                id=task["instance_id"],
                db_id=task["selected_database"],
                question=task["query"],
                gold_sqls=sqls,
                order=bool(_conditions(task.get("conditions")).get("order", False)),
                knowledge_ids=tuple(int(k) for k in as_list(gt.get("external_knowledge"))),
                gold_tables=gold_tables(sqls),
            )
        )
    return tasks
