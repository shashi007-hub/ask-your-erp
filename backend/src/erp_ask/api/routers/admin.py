"""Admin: rebuild the schema index (POST /api/admin/index/rebuild) and poll the job."""

from uuid import UUID

from fastapi import APIRouter, status

from erp_ask.api.deps import ContainerDep, CsrfPrincipalDep, PrincipalDep
from erp_ask.api.schemas.schema import JobCreatedOut, JobOut, RebuildIn
from erp_ask.auth.service import Principal
from erp_ask.domain.errors import ForbiddenError, NotFoundError

router = APIRouter(prefix="/admin", tags=["admin"])


def _require_admin(principal: Principal) -> None:
    if not principal.user.is_admin:
        raise ForbiddenError("Only an admin can do this.")


@router.post("/index/rebuild", status_code=status.HTTP_202_ACCEPTED)
async def rebuild(
    body: RebuildIn, principal: CsrfPrincipalDep, container: ContainerDep
) -> JobCreatedOut:
    _require_admin(principal)
    job = container.index.jobs.start(body.describe_missing)
    return JobCreatedOut(job_id=job.id)


@router.get("/jobs/{job_id}")
async def job(job_id: UUID, principal: PrincipalDep, container: ContainerDep) -> JobOut:
    _require_admin(principal)
    found = container.index.jobs.get(job_id)
    if found is None:
        raise NotFoundError("No such job")
    r = found.report
    return JobOut(
        status=found.status, progress=r.progress, cost_inr=await container.index.jobs.cost(found),
        tables=r.tables, described=r.described, embedded=r.embedded, unchanged=r.unchanged,
        error=found.error,
    )  # fmt: skip
