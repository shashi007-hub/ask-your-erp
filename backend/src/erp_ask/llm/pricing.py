"""Loads config/pricing.yaml and prices a call in INR at the time it was made."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import yaml
from pydantic import BaseModel

from erp_ask.llm.client import Usage

PER_TOKENS = Decimal(1_000_000)


class Price(BaseModel, frozen=True):
    valid_from: date
    input: Decimal
    output: Decimal
    cached_input: Decimal | None = None  # falls back to the input price


class PriceBook:
    def __init__(self, prices: dict[str, list[Price]]) -> None:
        self._prices = {m: sorted(p, key=lambda x: x.valid_from) for m, p in prices.items()}

    @classmethod
    def load(cls, path: Path) -> "PriceBook":
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        prices = {
            m: [Price.model_validate(e) for e in entries] for m, entries in data["prices"].items()
        }
        return cls(prices)

    def price_at(self, model: str, on: date) -> Price:
        valid = [p for p in self._prices.get(model, []) if p.valid_from <= on]
        if not valid:
            raise ValueError(f"No price for model {model!r} on {on}; add it to pricing.yaml")
        return valid[-1]

    def cost_inr(self, model: str, usage: Usage, on: date) -> Decimal:
        price = self.price_at(model, on)
        cached = min(usage.cached_tokens, usage.prompt_tokens)
        cached_rate = price.cached_input if price.cached_input is not None else price.input
        total = (
            (usage.prompt_tokens - cached) * price.input
            + cached * cached_rate
            + usage.completion_tokens * price.output
        )
        return (total / PER_TOKENS).quantize(Decimal("0.000001"))
