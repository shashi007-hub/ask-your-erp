import pytest

from erp_ask.domain.errors import UnsafeSqlError
from erp_ask.llm.replies import parse_sql_reply, parse_summary_reply


def test_sql_reply_variants() -> None:
    assert parse_sql_reply("```sql\nSELECT 1\n```").sql == "SELECT 1"
    assert parse_sql_reply("<think>hmm ```sql x```</think>\nSELECT 2").sql == "SELECT 2"
    assert parse_sql_reply("CANNOT_ANSWER: no payroll data").refusal == "no payroll data"
    with pytest.raises(UnsafeSqlError):
        parse_sql_reply("I think you should look at the orders table.")


def test_summary_reply_json_and_fallback() -> None:
    text = 'Sure! {"summary": "3 orders.", "assumptions": ["confirmed only"]}'
    assert parse_summary_reply(text) == ("3 orders.", ["confirmed only"])
    assert parse_summary_reply("Just text") == ("Just text", [])
