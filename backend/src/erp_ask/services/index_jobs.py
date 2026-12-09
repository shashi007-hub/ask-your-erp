"""Index rebuild jobs: one at a time, in-process, with progress and cost (GET /admin/jobs/{id})."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID, uuid4

import structlog

from erp_ask.domain.errors import IndexJobRunningError
from erp_ask.domain.ports import LlmCallRepository
from erp_ask.indexing.indexer import Indexer, IndexReport

log = structlog.get_logger()
JobStatus = Literal["running", "done", "failed"]


@dataclass
class IndexJob:
    id: UUID
    status: JobStatus = "running"
    report: IndexReport = field(default_factory=IndexReport)
    error: str | None = None


class IndexJobs:
    def __init__(
        self,
        indexer: Indexer,
        calls: LlmCallRepository,
        on_done: Callable[[], Awaitable[None]],
    ) -> None:
        self._indexer = indexer
        self._calls = calls
        self._on_done = on_done  # reload retrievers from the new cards
        self._jobs: dict[UUID, IndexJob] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    def start(self, describe_missing: bool) -> IndexJob:
        if any(j.status == "running" for j in self._jobs.values()):
            raise IndexJobRunningError("An index rebuild is already running.")
        job = IndexJob(uuid4())
        self._jobs[job.id] = job
        task = asyncio.create_task(self._run(job, describe_missing), name=f"index-{job.id}")
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return job

    async def run_now(self, describe_missing: bool) -> IndexJob:
        """For the CLI (`make index`): same job, awaited."""
        job = IndexJob(uuid4())
        self._jobs[job.id] = job
        await self._run(job, describe_missing)
        return job

    def get(self, job_id: UUID) -> IndexJob | None:
        return self._jobs.get(job_id)

    async def cost(self, job: IndexJob) -> float:
        return await self._calls.for_index_job(job.id)

    async def _run(self, job: IndexJob, describe_missing: bool) -> None:
        def progress(report: IndexReport) -> None:
            job.report = report

        try:
            job.report = await self._indexer.run(job.id, describe_missing, progress)
            await self._on_done()
            job.status = "done"
        except Exception as exc:
            log.exception("index_job_failed", job_id=str(job.id))
            job.status, job.error = "failed", type(exc).__name__
