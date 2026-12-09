"""`make index`: build or refresh the schema cards from the command line (same job as the API).

python -m erp_ask.indexing.cli [--no-describe]
"""

import argparse
import asyncio

from erp_ask.container import build_container
from erp_ask.settings import Settings


async def run(describe_missing: bool) -> None:
    container = build_container(Settings())
    try:
        jobs = container.index.jobs
        job = await jobs.run_now(describe_missing)
        r = job.report
        print(
            f"{job.status}: {r.tables} tables, {r.described} described by the LLM, "
            f"{r.embedded} embedded, {r.unchanged} unchanged, {r.removed} removed, "
            f"cost ₹{await jobs.cost(job):.4f}" + (f", error {job.error}" if job.error else "")
        )
    finally:
        await container.aclose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="erp-index")
    parser.add_argument("--no-describe", action="store_true", help="skip LLM descriptions (free)")
    args = parser.parse_args()
    asyncio.run(run(not args.no_describe))


if __name__ == "__main__":
    main()
