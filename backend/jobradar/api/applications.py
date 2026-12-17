import csv
import io
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.exc import IntegrityError

from jobradar.api.deps import SessionDep
from jobradar.api.schemas import ApplicationCreate, ApplicationPage, ApplicationUpdate
from jobradar.db.models import ApplicationStatus
from jobradar.db.repositories import ApplicationDetail, ApplicationExportRow, ApplicationRepository

router = APIRouter(tags=["applications"])

_CSV_COLUMNS = list(ApplicationExportRow.model_fields)
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

StatusQuery = Annotated[list[ApplicationStatus] | None, Query()]


def _cell(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    # Spreadsheet apps run cells that start with these as formulas.
    return "'" + text if text.startswith(_FORMULA_PREFIXES) else text


@router.post(
    "/applications",
    status_code=201,
    responses={
        404: {"description": "Job not found"},
        409: {"description": "Application for this job already exists"},
    },
)
async def create_application(body: ApplicationCreate, session: SessionDep) -> ApplicationDetail:
    repo = ApplicationRepository(session)
    data = body.model_dump()
    data["applied_on"] = body.applied_on or datetime.now(UTC).date()
    try:
        app_id = await repo.create(**data)
        if app_id is None:
            raise HTTPException(status_code=404, detail="job not found")
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=409, detail="an application for this job already exists"
        ) from None
    app = await repo.get(app_id)
    assert app is not None
    return app


@router.get("/applications")
async def list_applications(
    session: SessionDep,
    status: StatusQuery = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApplicationPage:
    items = await ApplicationRepository(session).list(status or [], limit, offset)
    return ApplicationPage(items=items, limit=limit, offset=offset)


@router.get("/applications/export.csv", response_class=Response)
async def export_applications(session: SessionDep, status: StatusQuery = None) -> Response:
    rows = await ApplicationRepository(session).export_rows(status or [])
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_CSV_COLUMNS)
    for row in rows:
        writer.writerow(_cell(getattr(row, c)) for c in _CSV_COLUMNS)
    day = datetime.now(UTC).date().isoformat()
    return Response(
        content="﻿" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="applications-{day}.csv"'},
    )


@router.get("/applications/{app_id}", responses={404: {"description": "Application not found"}})
async def get_application(app_id: int, session: SessionDep) -> ApplicationDetail:
    app = await ApplicationRepository(session).get(app_id)
    if app is None:
        raise HTTPException(status_code=404, detail="application not found")
    return app


@router.patch(
    "/applications/{app_id}",
    responses={
        404: {"description": "Application not found"},
        422: {"description": "Invalid body, or job fields edited on a job-linked application"},
    },
)
async def update_application(
    app_id: int, body: ApplicationUpdate, session: SessionDep
) -> ApplicationDetail:
    repo = ApplicationRepository(session)
    if body.model_fields_set & {"company", "title", "url", "location"}:
        current = await repo.get(app_id)
        if current is not None and current.job_id is not None:
            raise HTTPException(
                status_code=422, detail="company, title, url and location come from the job"
            )
    if not await repo.update(app_id, body.model_dump(exclude_unset=True)):
        raise HTTPException(status_code=404, detail="application not found")
    await session.commit()
    app = await repo.get(app_id)
    assert app is not None
    return app


@router.delete(
    "/applications/{app_id}",
    status_code=204,
    responses={404: {"description": "Application not found"}},
)
async def delete_application(app_id: int, session: SessionDep) -> None:
    if not await ApplicationRepository(session).delete(app_id):
        raise HTTPException(status_code=404, detail="application not found")
    await session.commit()
