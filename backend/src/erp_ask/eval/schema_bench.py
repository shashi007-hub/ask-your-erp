"""External schema-retrieval benchmark (Snowflake/SQL-Schema-Retrieval, BEIR layout).

Per question, rank only the tables of its own database (the `db__table` id prefix) and score
recall@10 and nDCG@10 against the tables its gold SQL uses (docs/07-evaluation.md).
Data: eval/data/external/sql-schema-retrieval/<subset>/{corpus.jsonl, queries.jsonl, qrels/test.tsv}
"""

import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from erp_ask.domain.cards import Card, ScoredCard
from erp_ask.eval.bench_docs import card_columns
from erp_ask.settings import REPO_ROOT

DATA = REPO_ROOT / "eval" / "data" / "external" / "sql-schema-retrieval"
CARD_CHARS = 2500  # documented card: description + every column with a short meaning
DOC_CHARS = 1500  # schema header + first sample rows; keeps CPU embedding time reasonable


@dataclass(frozen=True)
class BenchQuery:
    id: str
    text: str
    db: str
    gold: frozenset[str]


@dataclass(frozen=True)
class Subset:
    name: str
    docs: dict[str, list[Card]]  # db -> its tables as cards
    queries: list[BenchQuery]


def _db(doc_id: str) -> str:
    return doc_id.split("__", 1)[0]


def load_subset(
    name: str,
    with_names: bool = False,
    root: Path = DATA,
    cards: dict[str, str] | None = None,
    notes: dict[str, list[tuple[str, str]]] | None = None,
) -> Subset:
    """`cards` (doc id -> generated description) turns each document into an Odoo-style card:
    name and description on top of the same bare text. With `notes` (official column docs) the
    card lists every column with its meaning instead of the bare text, like an Odoo card."""
    folder = root / name
    docs: dict[str, list[Card]] = defaultdict(list)
    for line in (folder / "corpus.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        body = d["text"][:DOC_CHARS]
        table = d["_id"].split("__", 1)[1]
        # The LLM reranker reads only key + description (as in the app), so it needs one too.
        described = cards.get(d["_id"], "") if cards is not None else ""
        if described and notes and d["_id"] in notes:
            text = f"TABLE {table} — {described}\n{card_columns(notes[d['_id']])}"[:CARD_CHARS]
        elif described:
            text = f"TABLE {table} — {described}\n{body}"
        else:
            text = f"table {table}\n{body}" if with_names or cards is not None else body
        docs[_db(d["_id"])].append(Card("table", d["_id"], text, described, "none", ""))
    gold: dict[str, set[str]] = defaultdict(set)
    for line in (folder / "qrels" / "test.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        qid, doc_id, score = line.split("\t")
        if float(score) > 0:
            gold[qid].add(doc_id)
    queries = []
    for line in (folder / "queries.jsonl").read_text(encoding="utf-8").splitlines():
        q = json.loads(line)
        if q["_id"] in gold:
            dbs = {_db(d) for d in gold[q["_id"]]}
            queries.append(BenchQuery(q["_id"], q["text"], dbs.pop(), frozenset(gold[q["_id"]])))
    return Subset(name, dict(docs), queries)


def recall_at(ranked: list[str], gold: frozenset[str], k: int = 10) -> float:
    return len(set(ranked[:k]) & gold) / len(gold)


def ndcg_at(ranked: list[str], gold: frozenset[str], k: int = 10) -> float:
    dcg = sum(1 / math.log2(i + 2) for i, key in enumerate(ranked[:k]) if key in gold)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(gold))))
    return dcg / ideal


def keys(ranked: list[ScoredCard]) -> list[str]:
    return [s.card.key for s in ranked]
