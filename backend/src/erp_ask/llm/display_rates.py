"""Display-only currency rates from config/pricing.yaml (`display_rates`); costs stay in INR."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class DisplayRate(BaseModel, frozen=True):
    code: str
    inr_per_unit: Decimal = Field(gt=0)
    as_of: date
    source: str


def load_display_rates(path: Path) -> list[DisplayRate]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    rates = data.get("display_rates") or {}
    return [DisplayRate.model_validate({"code": code, **entry}) for code, entry in rates.items()]
