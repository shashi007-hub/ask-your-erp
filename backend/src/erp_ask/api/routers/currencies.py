"""GET /api/usage/currencies: rates for the UI's ₹ / € switch (display only)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from erp_ask.api.deps import PrincipalDep, get_container
from erp_ask.container import Container

router = APIRouter(prefix="/usage", tags=["usage"])


class CurrencyRateOut(BaseModel):
    code: str
    inr_per_unit: float
    as_of: str
    source: str


class CurrenciesOut(BaseModel):
    base: str
    rates: list[CurrencyRateOut]


@router.get("/currencies")
async def currencies(
    _: PrincipalDep, container: Annotated[Container, Depends(get_container)]
) -> CurrenciesOut:
    return CurrenciesOut(
        base="INR",
        rates=[
            CurrencyRateOut(
                code=r.code,
                inr_per_unit=float(r.inr_per_unit),
                as_of=r.as_of.isoformat(),
                source=r.source,
            )
            for r in container.display_rates
        ],
    )
