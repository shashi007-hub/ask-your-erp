"""erp-bird: BIRD Mini-Dev end to end, one BIRD database at a time (docs/07-evaluation.md).

  python -m erp_ask.eval.bird.cli gold [--release 2024]      # free: run every gold SQL once
  python -m erp_ask.eval.bird.cli run --configs bird_app bird_full_schema [--hints both] [--db X]

--release 2024 (default) is the original Mini-Dev with published scores; 1024 the harder revision.

Per database: its own ERP database (bird_<db_id>, read-only role) and app database
(bird_app_<db_id>); the index is built blind (generic describe prompt, no glossary, no
examples). Real ₹: metered LLM.
Results append to eval/results/bird/minidev-<release>/<config>__<hints|nohints>.jsonl, one question
at a time;
finished ids are skipped, and questions the LLM provider failed (429, outage) are retried next run.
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

from erp_ask.container import build_container
from erp_ask.eval.bird.runner import GoldRows, gold_rows, run_many
from erp_ask.eval.bird.scoring import BirdScore
from erp_ask.eval.bird.suite import RELEASES, BirdQuestion, load_bird
from erp_ask.eval.cli import load_config
from erp_ask.settings import REPO_ROOT, Settings

OUT_ROOT = REPO_ROOT / "eval" / "results" / "bird"


def out_dir(release: str) -> Path:
    """Each release has its own folder: both number their questions 0-499."""
    return OUT_ROOT / f"minidev-{release}"


MAX_ROWS, TIMEOUT_MS = 10_000, 30_000


def bird_settings(db_id: str) -> Settings:
    base = Settings(llm_call_source="eval")
    app_url = make_url(base.app_database_url.get_secret_value()).set(database=f"bird_app_{db_id}")
    return Settings(
        llm_call_source="eval",
        erp_db_name=f"bird_{db_id}",
        app_database_url=SecretStr(app_url.render_as_string(hide_password=False)),
        describe_prompt="describe_table_generic",
        glossary_config=Path("eval/bird/none.yaml"),  # absent on purpose: no business rules
        overrides_config=Path("eval/bird/none.yaml"),
        erp_max_rows=MAX_ROWS,
        erp_statement_timeout_ms=TIMEOUT_MS,
    )


def done_ids(path: Path) -> set[int]:
    if not path.exists():
        return set()
    lines = path.read_text(encoding="utf-8").splitlines()
    return {json.loads(line)["id"] for line in lines if line}


async def run_database(db_id: str, questions: list[BirdQuestion], args: argparse.Namespace) -> None:
    settings = bird_settings(db_id)
    container = build_container(settings)
    try:
        job = await container.index.jobs.run_now(describe_missing=True)
        cost = await container.index.jobs.cost(job)
        print(f"{db_id}: index {job.status}, {job.report.tables} tables, ₹{cost:.4f}")
        await container.questions.schema.build()
        gold: dict[int, GoldRows] = {}
        for q in questions:
            try:
                gold[q.id] = await gold_rows(container.erp_db, q.gold_sql, MAX_ROWS, TIMEOUT_MS)
            except Exception as err:
                print(f"  gold {q.id} unusable: {type(err).__name__}: {str(err)[:120]}")
        for name in args.configs:
            config = load_config(name, settings)
            for hints in args.hint_modes:
                path = out_dir(args.release) / f"{name}__{'hints' if hints else 'nohints'}.jsonl"
                skip = done_ids(path)
                todo = [(q, gold[q.id]) for q in questions if q.id in gold and q.id not in skip]
                deps = container.questions.pipeline
                with path.open("a", encoding="utf-8") as f:

                    def save(score: BirdScore, f: TextIO = f) -> None:
                        f.write(json.dumps(asdict(score), default=str) + "\n")
                        f.flush()

                    scores = await run_many(todo, config, hints, deps, args.concurrency, save)
                kept = [s for s in scores if not s.provider_failed]
                ok, lost = sum(s.strict for s in kept), len(scores) - len(kept)
                print(f"  {name} hints={hints}: {ok}/{len(kept)} strict, {lost} provider failures")
    finally:
        await container.aclose()


async def gold_check(release: str) -> None:
    by_db: dict[str, list[BirdQuestion]] = defaultdict(list)
    for q in load_bird(release):
        by_db[q.db_id].append(q)
    report = {}
    for db_id, questions in by_db.items():
        container = build_container(bird_settings(db_id))
        try:
            for q in questions:
                try:
                    rows = await gold_rows(container.erp_db, q.gold_sql, MAX_ROWS, TIMEOUT_MS)
                    report[q.id] = {"db": db_id, "rows": len(rows)}
                except Exception as err:
                    report[q.id] = {"db": db_id, "error": f"{type(err).__name__}: {str(err)[:200]}"}
        finally:
            await container.aclose()
    out = out_dir(release)
    out.mkdir(parents=True, exist_ok=True)
    (out / "gold-check.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    bad = [k for k, v in report.items() if "error" in v]
    empty = [k for k, v in report.items() if v.get("rows") == 0]
    print(f"gold: {len(report)} questions, {len(bad)} fail, {len(empty)} return no rows")


async def run(args: argparse.Namespace) -> None:
    out_dir(args.release).mkdir(parents=True, exist_ok=True)
    by_db: dict[str, list[BirdQuestion]] = defaultdict(list)
    for q in load_bird(args.release):
        if not args.db or q.db_id in args.db:
            by_db[q.db_id].append(q)
    for db_id, questions in by_db.items():
        await run_database(db_id, questions[: args.limit], args)


def main() -> None:
    parser = argparse.ArgumentParser(prog="erp-bird")
    sub = parser.add_subparsers(dest="command", required=True)
    g = sub.add_parser("gold")
    g.add_argument("--release", choices=sorted(RELEASES), default="2024")
    r = sub.add_parser("run")
    r.add_argument("--release", choices=sorted(RELEASES), default="2024")
    r.add_argument("--configs", nargs="+", default=["bird_app", "bird_full_schema"])
    r.add_argument("--hints", choices=["both", "on", "off"], default="both")
    r.add_argument("--db", nargs="*", default=None)
    r.add_argument("--limit", type=int, default=None)  # first N questions per database: smoke runs
    r.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args()
    modes = {"both": [False, True], "on": [True], "off": [False]}
    args.hint_modes = modes.get(getattr(args, "hints", ""), [])
    asyncio.run(gold_check(args.release) if args.command == "gold" else run(args))


if __name__ == "__main__":
    main()
