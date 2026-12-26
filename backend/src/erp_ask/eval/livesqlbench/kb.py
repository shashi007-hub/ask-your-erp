"""A LiveSQLBench database's knowledge base (<db>_kb.jsonl) as a glossary file the app reads like
config/glossary.yaml: one rule per KB entry, retrieved per question by the rules step.

Entries build on others (`children_knowledge`); their definitions are written into the parent's
rule, so retrieving "Specific Yield" also brings the terms it is defined with.
"""

import json
import re
from pathlib import Path
from typing import Any

import yaml

from erp_ask.eval.livesqlbench.suite import LSB_DATA, as_list

GLOSSARIES = LSB_DATA / "glossary"
MAX_RULE_CHARS = 2_000

Entry = dict[str, Any]


def load_kb(db_id: str) -> dict[int, Entry]:
    path = LSB_DATA / "hf" / db_id / f"{db_id}_kb.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    return {int(e["id"]): e for e in (json.loads(line) for line in lines if line.strip())}


def children(entry: Entry) -> list[int]:
    return [int(c) for c in as_list(entry.get("children_knowledge")) if int(c) >= 0]


def _built_on(kb: dict[int, Entry], root: int) -> list[Entry]:
    seen, todo, found = {root}, children(kb[root]), []
    while todo:
        cid = todo.pop(0)
        if cid in seen or cid not in kb:
            continue
        seen.add(cid)
        found.append(kb[cid])
        todo.extend(children(kb[cid]))
    return found


def rule_text(kb: dict[int, Entry], kid: int) -> str:
    entry = kb[kid]
    text = f"{entry['knowledge']}: {entry['description']} Definition: {entry['definition']}"
    parts = [f"{c['knowledge']} = {c['definition']}" for c in _built_on(kb, kid)]
    if parts:
        text += " Uses: " + " | ".join(parts)
    return " ".join(text.split())[:MAX_RULE_CHARS]


def _key(entry: Entry) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(entry["knowledge"]).lower()).strip("_")[:60]
    return f"kb{entry['id']}_{slug}"


def write_glossary(db_id: str, out_dir: Path = GLOSSARIES) -> Path:
    kb = load_kb(db_id)
    rules = [{"key": _key(kb[k]), "text": rule_text(kb, k)} for k in sorted(kb)]
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{db_id}.yaml"
    path.write_text(yaml.safe_dump({"rules": rules}, sort_keys=False), encoding="utf-8")
    return path
