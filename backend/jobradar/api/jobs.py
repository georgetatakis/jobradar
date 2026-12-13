from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from jobradar.api.deps import SessionDep
from jobradar.api.schemas import JobPage, JobStatusUpdate
from jobradar.db.repositories import JobDetail, JobFilters, JobRepository

router = APIRouter(tags=["jobs"])


@router.get("/jobs")
async def list_jobs(
    session: SessionDep,
    filters: Annotated[JobFilters, Query()],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> JobPage:
    items = await JobRepository(session).ranked(filters, limit, offset)
    return JobPage(items=items, limit=limit, offset=offset)


@router.get("/jobs/{job_id}", responses={404: {"description": "Job not found"}})
async def get_job(job_id: int, session: SessionDep) -> JobDetail:
    job = await JobRepository(session).get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return job


@router.patch(
    "/jobs/{job_id}",
    responses={
        404: {"description": "Job not found"},
        409: {"description": "Job has an application"},
    },
)
async def update_job_status(job_id: int, body: JobStatusUpdate, session: SessionDep) -> JobDetail:
    repo = JobRepository(session)
    if await repo.has_application(job_id):
        raise HTTPException(
            status_code=409, detail="job has an application; its status follows the application"
        )
    if not await repo.set_status(job_id, body.status):
        raise HTTPException(status_code=404, detail="job not found")
    await session.commit()
    job = await repo.get(job_id)
    assert job is not None
    return job
