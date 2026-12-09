"""erp-eval: run a suite through a pipeline config, or compare result files (docs/07-evaluation.md).

  erp-eval run --suite own-erp --config dense_names --runs 3 [--split dev|test|all]
  erp-eval compare eval/results/*.json > eval/results/ablation.md

Uses the real metered LLM chain (costs real ₹) and the read-only ERP executor.
"""

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

from erp_ask.container import build_container
from erp_ask.eval.report import failure_counts, markdown_table, runs_json, summarize_runs
from erp_ask.eval.runner import evaluate_once
from erp_ask.eval.suite import load_suite
from erp_ask.pipeline.config import PipelineConfig
from erp_ask.settings import REPO_ROOT, Settings

RESULTS = REPO_ROOT / "eval" / "results"


def load_config(name_or_path: str, settings: Settings) -> PipelineConfig:
    path = Path(name_or_path)
    if not path.suffix:
        path = settings.pipeline_config_dir / f"{name_or_path}.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return PipelineConfig(name=path.stem, **data)


async def run(args: argparse.Namespace) -> Path:
    settings = Settings(llm_call_source="eval")
    config = load_config(args.config, settings)
    questions = load_suite(args.suite, args.split)[: args.limit]
    container = build_container(settings)
    try:
        await container.questions.schema.build()
        deps = container.questions.pipeline
        runs = [
            await evaluate_once(questions, config, deps, args.concurrency) for _ in range(args.runs)
        ]
    finally:
        await container.aclose()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = RESULTS / f"{args.suite}__{config.name}__{stamp}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "suite": args.suite, "split": args.split, "config": config.model_dump(),
        "runs": args.runs, "questions": len(questions), "created_at": stamp,
        "summary": summarize_runs(runs), "failures": failure_counts(runs),
        "results": runs_json(runs),
    }  # fmt: skip
    out.write_text(json.dumps(payload, indent=1, default=str), encoding="utf-8")
    return out


def compare(paths: list[Path]) -> str:
    results = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
    return markdown_table(results)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="erp-eval")
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run")
    r.add_argument("--suite", default="own-erp")
    r.add_argument("--config", required=True)
    r.add_argument("--runs", type=int, default=3)
    r.add_argument("--split", choices=["dev", "test", "all"], default="all")
    r.add_argument("--limit", type=int, default=None)  # first N questions: smoke runs
    r.add_argument("--concurrency", type=int, default=1)  # avoids Sarvam 429 bursts
    c = sub.add_parser("compare")
    c.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    if args.command == "run":
        print(asyncio.run(run(args)))
    else:
        sys.stdout.write(compare(args.files))


if __name__ == "__main__":
    main()
