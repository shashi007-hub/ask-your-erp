from typing import Annotated

from fastapi import APIRouter, Depends

from erp_ask.api.deps import get_health_service
from erp_ask.api.schemas.health import HealthOut
from erp_ask.services.health import HealthService

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(service: Annotated[HealthService, Depends(get_health_service)]) -> HealthOut:
    report = await service.check()
    return HealthOut.model_validate(
        {
            "status": report.status,
            "erp_db": report.erp_db,
            "app_db": report.app_db,
            "index": report.index,
            "llm": report.llm,
        }
    )
