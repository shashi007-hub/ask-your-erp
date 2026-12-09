from datetime import date
from decimal import Decimal

from erp_ask.llm.client import Usage
from erp_ask.llm.pricing import Price, PriceBook
from erp_ask.settings import REPO_ROOT

BOOK = PriceBook(
    {
        "m": [
            Price(
                valid_from=date(2026, 1, 1),
                input=Decimal(14),
                cached_input=Decimal("0.25"),
                output=Decimal(55),
            ),
            Price(valid_from=date(2027, 1, 1), input=Decimal(25), output=Decimal(105)),
        ]
    }
)


def test_cost_bills_cached_prompt_tokens_at_cached_rate() -> None:
    usage = Usage(prompt_tokens=5_000, completion_tokens=300, cached_tokens=1_000)
    # 4000 x 14 + 1000 x 0.25 + 300 x 55 = 72_750 per 1M tokens
    assert BOOK.cost_inr("m", usage, date(2026, 12, 7)) == Decimal("0.072750")


def test_price_change_applies_only_from_its_valid_from_date() -> None:
    usage = Usage(prompt_tokens=1_000_000, completion_tokens=0)
    assert BOOK.cost_inr("m", usage, date(2026, 12, 31)) == Decimal(14)
    assert BOOK.cost_inr("m", usage, date(2027, 1, 1)) == Decimal(25)


def test_every_configured_model_has_a_price() -> None:
    from erp_ask.llm.models_config import ModelCatalog

    book = PriceBook.load(REPO_ROOT / "config/pricing.yaml")
    catalog = ModelCatalog.load(REPO_ROOT / "config/models.yaml")
    for spec in catalog.roles.values():
        assert book.price_at(spec.model, date(2026, 12, 7)).input > 0
