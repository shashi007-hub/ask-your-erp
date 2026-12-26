"""BIRD Mini-Dev scoring: strict (official) vs lenient comparison, gold tables, hint text."""

import asyncio
import json
from pathlib import Path
from uuid import uuid4

from erp_ask.eval.bird.scoring import BirdScore, lenient_match, strict_match
from erp_ask.eval.bird.suite import BirdQuestion, _records, gold_tables
from erp_ask.eval.runner import ListSink
from erp_ask.pipeline.events import PipelineEvent


def test_strict_ignores_row_order_and_duplicates_like_bird() -> None:
    gold = [("a", 1), ("b", 2)]
    assert strict_match(gold, [("b", 2), ("a", 1), ("a", 1)])


def test_strict_rejects_extra_column_but_lenient_accepts_it() -> None:
    gold = [("a",), ("b",)]
    pred = [("a", 10), ("b", 20)]
    assert not strict_match(gold, pred)
    assert lenient_match(gold, pred)


def test_floats_compare_after_rounding() -> None:
    assert strict_match([(0.3,)], [(0.30000001,)])


def test_gold_tables_skip_ctes() -> None:
    sql = "WITH c AS (SELECT * FROM frpm) SELECT * FROM c JOIN schools s ON s.cdscode = c.cdscode"
    assert gold_tables(sql) == ("frpm", "schools")


def test_hint_is_appended_only_when_asked_and_present() -> None:
    q = BirdQuestion(1, "db", "How many?", "x = y", "SELECT 1", "simple", ())
    assert q.ask(False) == "How many?"
    assert q.ask(True) == "How many?\nHint: x = y"
    assert (
        BirdQuestion(2, "db", "How many?", " ", "SELECT 1", "simple", ()).ask(True) == "How many?"
    )


def _score(error_code: str | None) -> BirdScore:
    return BirdScore(1, "db", "simple", "bird_app", False, "failed", False, False, False, False,
                     0, 1, 0.0, 0, None, "x", error_code)  # fmt: skip


def test_rate_limited_question_is_marked_for_rerun_not_scored() -> None:
    sink = ListSink()
    event = PipelineEvent("error", {"code": "llm_unavailable", "message": "busy (HTTP 429)"})
    asyncio.run(sink.emit(uuid4(), event))
    assert sink.error_code() == "llm_unavailable"
    assert _score(sink.error_code()).provider_failed
    assert not _score("sql_error").provider_failed


def test_both_releases_file_formats_load(tmp_path: Path) -> None:
    row = {
        "question_id": 0,
        "db_id": "d",
        "question": "q",
        "SQL": "SELECT 1",
        "difficulty": "simple",
    }
    (tmp_path / "a.json").write_text(json.dumps([row]), encoding="utf-8")
    (tmp_path / "b.jsonl").write_text(json.dumps(row) + "\n\n", encoding="utf-8")
    assert _records(tmp_path / "a.json") == _records(tmp_path / "b.jsonl") == [row]
