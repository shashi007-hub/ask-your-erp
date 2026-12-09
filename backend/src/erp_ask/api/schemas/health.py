from typing import Literal

from pydantic import BaseModel


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    erp_db: bool
    app_db: bool
    index: bool
    llm: Literal["sarvam", "stub"]
