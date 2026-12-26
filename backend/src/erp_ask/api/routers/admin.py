"""Admin: rebuild the schema index (POST /api/admin/index/rebuild) and poll the job."""

from uuid import UUID

from fastapi import APIRouter, status

from erp_ask.api.deps import AdminCsrfDep, AdminDep, ContainerDep
from erp_ask.api.schemas.schema import JobCreatedOut, JobOut, RebuildIn
from erp_ask.domain.errors import NotFoundError

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/index/rebuild", status_code=status.HTTP_202_ACCEPTED)
async def rebuild(body: RebuildIn, _: AdminCsrfDep, container: ContainerDep) -> JobCreatedOut:
    job = container.index.jobs.start(body.describe_missing)
    return JobCreatedOut(job_id=job.id)


@router.get("/jobs/{job_id}")
async def job(job_id: UUID, _: AdminDep, container: ContainerDep) -> JobOut:
    found = container.index.jobs.get(job_id)
    if found is None:
        raise NotFoundError("No such job")
    r = found.report
    return JobOut(
        status=found.status, progress=r.progress, cost_inr=await container.index.jobs.cost(found),
        tables=r.tables, described=r.described, embedded=r.embedded, unchanged=r.unchanged,
        error=found.error,
    )  # fmt: skip
