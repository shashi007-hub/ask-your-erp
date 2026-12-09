"""Generate table descriptions for external benchmark subsets, the way a new deployment would.

Blind by construction: reads only corpus.jsonl (table name, columns, sample rows), never the
questions or qrels. One shot: refuses to overwrite an existing file (pass --force to redo, and
report that you did). Output: eval/data/external/generated-cards/<subset>.json {doc_id: text}.

python -m erp_ask.eval.bench_cards --subsets beaver,livesqlbench_large_table
python -m erp_ask.eval.bench_cards --subsets livesqlbench_large_table --docs
--docs adds the official column notes (eval/bench_docs.py) to each table, as Odoo help text is
added, and writes <subset>.docs.json.
"""

import argparse
import asyncio
import json

import structlog

from erp_ask.container import build_container
from erp_ask.eval.bench_docs import column_notes, notes_block
from erp_ask.eval.schema_bench import DATA, DOC_CHARS
from erp_ask.llm.client import LLMClient
from erp_ask.llm.models_config import ModelCatalog
from erp_ask.llm.prompt_loader import load_prompt
from erp_ask.llm.replies import parse_json_object
from erp_ask.settings import REPO_ROOT, Settings

log = structlog.get_logger()
OUT = REPO_ROOT / "eval" / "data" / "external" / "generated-cards"
BATCH = 8
PROMPT = load_prompt("describe_table_generic")


def table_docs(subset: str, with_notes: bool = False) -> dict[str, str]:
    """doc id (db__table) -> the same truncated text the bare-document rows search (+ notes)."""
    notes = column_notes() if with_notes else {}
    docs = {}
    for line in (DATA / subset / "corpus.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        docs[d["_id"]] = d["text"][:DOC_CHARS]
        if d["_id"] in notes:
            docs[d["_id"]] += "\ncolumn notes (from the database's documentation):\n"
            docs[d["_id"]] += notes_block(notes[d["_id"]])
    return docs


async def describe_batch(
    llm: LLMClient, models: ModelCatalog, batch: dict[str, str]
) -> dict[str, str]:
    listing = "\n\n".join(f"table: {doc_id}\n{text}" for doc_id, text in batch.items())
    messages = PROMPT.render(tables=listing)
    reply = await llm.chat(models.request("describe_schema", messages, PROMPT.version))
    data = parse_json_object(reply.content)
    return {k: str(v).strip() for k, v in data.items() if k in batch and str(v).strip()}


async def describe_subset(
    llm: LLMClient, models: ModelCatalog, subset: str, with_notes: bool = False
) -> dict[str, str]:
    docs = table_docs(subset, with_notes)
    ids = list(docs)
    batches = [{i: docs[i] for i in ids[n : n + BATCH]} for n in range(0, len(ids), BATCH)]
    limit, found = asyncio.Semaphore(4), dict[str, str]()

    async def one(batch: dict[str, str]) -> None:
        async with limit:
            for attempt in (1, 2):  # one retry: a malformed JSON reply is the usual failure
                try:
                    found.update(await describe_batch(llm, models, batch))
                    break
                except Exception as exc:  # after the retry, those tables keep their bare text
                    log.warning("bench_describe_failed", subset=subset, attempt=attempt,
                                error=type(exc).__name__)  # fmt: skip

    await asyncio.gather(*(one(b) for b in batches))
    log.info("bench_described", subset=subset, tables=len(docs), described=len(found))
    return found


async def main(subsets: list[str], force: bool, with_notes: bool) -> None:
    container = build_container(Settings(llm_call_source="eval"))
    try:
        llm, models = container.llm, container.models
        for subset in subsets:
            path = OUT / (f"{subset}.docs.json" if with_notes else f"{subset}.json")
            if path.exists() and not force:
                print(f"{path} exists: one shot, not regenerating (use --force and say so)")
                continue
            found = await describe_subset(llm, models, subset, with_notes)
            OUT.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(found, indent=1, sort_keys=True), encoding="utf-8")
            print(path, len(found))
    finally:
        await container.aclose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="bench-cards")
    parser.add_argument("--subsets", default="beaver,livesqlbench_large_table")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--docs", action="store_true", help="add official column notes")
    args = parser.parse_args()
    asyncio.run(main(args.subsets.split(","), args.force, args.docs))
