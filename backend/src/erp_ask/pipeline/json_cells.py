"""DB cells -> JSON-safe values (Decimal -> float, dates -> ISO strings, Odoo jsonb names kept)."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID


def json_cell(value: object) -> object:
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    if isinstance(value, timedelta):
        return value.total_seconds()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(k): json_cell(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [json_cell(v) for v in value]
    if isinstance(value, bytes | memoryview):
        return "<binary>"
    return str(value)
