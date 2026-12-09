"""Parsing model replies: SQL (or a refusal) from the SQL writer, JSON from the summarizer."""

import json
import re
from dataclasses import dataclass

from erp_ask.domain.errors import UnsafeSqlError

_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE = re.compile(r"```(?:sql|postgresql)?\s*\n?(.*?)```", re.DOTALL | re.IGNORECASE)
_REFUSAL = re.compile(r"CANNOT_ANSWER\s*:?\s*(.*)", re.IGNORECASE)


@dataclass(frozen=True)
class SqlReply:
    sql: str | None
    refusal: str | None


def parse_sql_reply(text: str) -> SqlReply:
    body = _THINK.sub("", text).strip()
    fence = _FENCE.search(body)
    if fence and fence.group(1).strip():
        return SqlReply(sql=fence.group(1).strip(), refusal=None)
    refusal = _REFUSAL.search(body)
    if refusal:
        reason = refusal.group(1).strip().splitlines()[0] if refusal.group(1).strip() else ""
        return SqlReply(sql=None, refusal=reason or "The data cannot answer this question.")
    if re.match(r"(?is)^\s*(select|with)\b", body):
        return SqlReply(sql=body, refusal=None)
    raise UnsafeSqlError("The model reply contained no SQL")


def parse_summary_reply(text: str) -> tuple[str, list[str]]:
    """(summary, assumptions). Falls back to the raw text when the JSON is malformed."""
    body = _THINK.sub("", text).strip()
    start, end = body.find("{"), body.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(body[start : end + 1])
            summary = str(data.get("summary", "")).strip()
            assumptions = [str(a) for a in data.get("assumptions", []) if str(a).strip()]
            if summary:
                return summary, assumptions
        except (json.JSONDecodeError, AttributeError):
            pass
    return body, []


def parse_json_object(text: str) -> dict[str, object]:
    """The first {...} object in a reply (thinking and code fences ignored); {} if none parses."""
    body = _THINK.sub("", text).strip()
    start, end = body.find("{"), body.rfind("}")
    if start == -1 or end <= start:
        return {}
    try:
        data = json.loads(body[start : end + 1])
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}
