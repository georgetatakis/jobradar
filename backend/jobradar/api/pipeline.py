from typing import Annotated

from fastapi import APIRouter, Query

from jobradar.api.deps import SessionDep
from jobradar.db.repositories import PipelineRunOut, PipelineRunRepository

router = APIRouter(tags=["pipeline"])


@router.get("/pipeline/runs")
async def list_runs(
    session: SessionDep, limit: Annotated[int, Query(ge=1, le=100)] = 20
) -> list[PipelineRunOut]:
    return await PipelineRunRepository(session).recent(limit)
