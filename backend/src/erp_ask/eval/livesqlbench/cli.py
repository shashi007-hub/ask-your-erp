"""erp-lsb: LiveSQLBench-large-v1 read-only tasks end to end, one database at a time.

  python -m erp_ask.eval.livesqlbench.cli index                 # blind schema cards, ~₹3
  python -m erp_ask.eval.livesqlbench.cli gold                  # free: run every gold SQL once
  python -m erp_ask.eval.livesqlbench.cli run [--configs ...] [--db X] [--limit N]

Per database: lsb_<db_id> (read-only role) and app database lsb_app_<db_id>. Schema cards are
written blind (generic describe prompt); the database's knowledge base is its glossary, used
only by configs with `rules` > 0. Results append to eval/results/livesqlbench/<config>.jsonl one
task at a time; finished ids are skipped, provider failures (429, outage) are retried next run.
"""

import argparse
import asyncio
import json
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

from pydantic import SecretStr
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.container import build_container
from erp_ask.eval.cli import load_config
from erp_ask.eval.livesqlbench.kb import write_glossary
from erp_ask.eval.livesqlbench.runner import (
    MAX_ROWS,
    TIMEOUT_MS,
    LsbScore,
    Rows,
    gold_rows,
    run_many,
)
from erp_ask.eval.livesqlbench.suite import PUBLIC, LsbTask, load_tasks
from erp_ask.settings import REPO_ROOT, Settings

OUT = REPO_ROOT / "eval" / "results" / "livesqlbench"
CONFIGS = ["lsb_app", "lsb_app_nokb", "lsb_full_schema", "lsb_full_schema_nokb"]


def lsb_settings(db_id: str) -> Settings:
    base = Settings(llm_call_source="eval")
    app_url = make_url(base.app_database_url.get_secret_value()).set(database=f"lsb_app_{db_id}")
    return Settings(
        llm_call_source="eval",
        erp_db_name=f"lsb_{db_id}",
        app_database_url=SecretStr(app_url.render_as_string(hide_password=False)),
        describe_prompt="describe_table_generic",
        glossary_config=write_glossary(db_id),
        overrides_config=Path("eval/bird/none.yaml"),  # absent on purpose
        erp_max_rows=MAX_ROWS,
        erp_statement_timeout_ms=TIMEOUT_MS,
    )


def done_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    lines = path.read_text(encoding="utf-8").splitlines()
    return {json.loads(line)["id"] for line in lines if line}


async def database_gold(tasks: list[LsbTask], engine: AsyncEngine) -> dict[str, Rows]:
    gold: dict[str, Rows] = {}
    for t in tasks:
        try:
            gold[t.id] = await gold_rows(engine, t.gold_sqls)
        except Exception as err:
            print(f"  gold {t.id} unusable: {type(err).__name__}: {str(err)[:120]}")
    return gold


async def run_database(db_id: str, tasks: list[LsbTask], args: argparse.Namespace) -> None:
    settings = lsb_settings(db_id)
    container = build_container(settings)
    try:
        job = await container.index.jobs.run_now(describe_missing=True)
        cost = await container.index.jobs.cost(job)
        print(f"{db_id}: index {job.status}, {job.report.tables} tables, ₹{cost:.4f}")
        await container.questions.schema.build()
        gold = await database_gold(tasks, container.erp_db)
        for name in args.configs:
            config = load_config(name, settings)
            path = OUT / f"{name}.jsonl"
            skip = done_ids(path)
            # An empty gold result stays in: upstream scores it as a fail, so must we.
            todo = [(t, gold[t.id]) for t in tasks if t.id in gold and t.id not in skip]
            with path.open("a", encoding="utf-8") as f:

                def save(score: LsbScore, f: TextIO = f) -> None:
                    f.write(json.dumps(asdict(score), default=str) + "\n")
                    f.flush()

                deps = container.questions.pipeline
                scores = await run_many(todo, config, deps, args.concurrency, save)
            kept = [s for s in scores if not s.provider_failed]
            ok, lost = sum(s.ex for s in kept), len(scores) - len(kept)
            print(f"  {name}: {ok}/{len(kept)} EX, {lost} provider failures")
    finally:
        await container.aclose()


def by_database(db: list[str] | None) -> dict[str, list[LsbTask]]:
    grouped: dict[str, list[LsbTask]] = defaultdict(list)
    for t in load_tasks():
        if not db or t.db_id in db:
            grouped[t.db_id].append(t)
    return grouped


async def gold_check() -> None:
    report: dict[str, dict[str, object]] = {}
    for db_id, tasks in by_database(None).items():
        container = build_container(lsb_settings(db_id))
        try:
            gold = await database_gold(tasks, container.erp_db)
            report |= {t.id: {"db": db_id, "rows": len(gold[t.id])} for t in tasks if t.id in gold}
            report |= {t.id: {"db": db_id, "error": True} for t in tasks if t.id not in gold}
        finally:
            await container.aclose()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "gold-check.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    bad = [k for k, v in report.items() if "error" in v]
    empty = [k for k, v in report.items() if v.get("rows") == 0]
    print(f"gold: {len(report)} tasks, {len(bad)} fail, {len(empty)} return no rows (scored 0)")


async def index_all() -> None:
    """Blind schema cards + glossary for every database with tasks (needs no gold SQL)."""
    lines = PUBLIC.read_text(encoding="utf-8").splitlines()
    for db_id in sorted({json.loads(line)["selected_database"] for line in lines if line}):
        container = build_container(lsb_settings(db_id))
        try:
            job = await container.index.jobs.run_now(describe_missing=True)
            cost = await container.index.jobs.cost(job)
            print(f"{db_id}: index {job.status}, {job.report.tables} tables, ₹{cost:.4f}")
        finally:
            await container.aclose()


async def run(args: argparse.Namespace) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for db_id, tasks in by_database(args.db).items():
        await run_database(db_id, tasks[: args.limit], args)


def main() -> None:
    parser = argparse.ArgumentParser(prog="erp-lsb")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("gold")
    sub.add_parser("index")
    r = sub.add_parser("run")
    r.add_argument("--configs", nargs="+", default=CONFIGS)
    r.add_argument("--db", nargs="*", default=None)
    r.add_argument("--limit", type=int, default=None)  # first N tasks per database: smoke runs
    r.add_argument("--concurrency", type=int, default=2)
    args = parser.parse_args()
    commands = {"gold": gold_check, "index": index_all}
    asyncio.run(commands[args.command]() if args.command in commands else run(args))


if __name__ == "__main__":
    main()
