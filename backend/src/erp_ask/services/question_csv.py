"""CSV export of a stored answer. Cells that look like formulas are neutralised (CSV injection)."""

import csv
import io
import json

from erp_ask.domain.questions import QuestionRecord

FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def result_csv(record: QuestionRecord) -> str:
    outcome = record.outcome
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    if outcome is None or not outcome.columns:
        writer.writerow(["no result"])
        return buffer.getvalue()
    writer.writerow([str(col.get("name", "")) for col in outcome.columns])
    for row in outcome.rows or []:
        writer.writerow([_cell(v) for v in row])
    return buffer.getvalue()


def _cell(value: object) -> str:
    if value is None:
        return ""
    text = json.dumps(value, ensure_ascii=False) if isinstance(value, dict | list) else str(value)
    return "'" + text if text.startswith(FORMULA_START) and not _is_number(text) else text


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True
