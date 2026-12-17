import hashlib
import json
from datetime import date
from typing import Any, cast

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import CursorResult, bindparam, delete, func, insert, select, text, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from jobradar.config import SearchProfileConfig
from jobradar.db.models import (
    Application,
    ApplicationEvent,
    ApplicationStatus,
    AtsType,
    ClassificationStatus,
    Company,
    Job,
    JobStatus,
    PipelineRun,
    RawPosting,
    RunStatus,
    SearchProfile,
    Seniority,
    Source,
    WorkplaceType,
)
from jobradar.db.session import UtcDatetime, utcnow


class PipelineRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: Source
    status: RunStatus
    started_at: UtcDatetime
    finished_at: UtcDatetime | None
    fetched: int
    inserted: int
    filtered: int
    classified: int
    errors: int
    error_message: str | None


class SearchProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    active: bool
    keywords: list[str]
    exclude_keywords: list[str]
    seniority: list[str]
    workplace: list[str]
    min_salary: int | None
    regions: list[str] | None
    max_years_experience: int | None
    updated_at: UtcDatetime


class JobDetail(BaseModel):
    id: int
    company: str
    title: str
    location: str | None
    workplace_type: WorkplaceType
    seniority: Seniority
    salary_min: int | None
    salary_max: int | None
    salary_currency: str | None
    description_text: str
    url: str
    posted_at: UtcDatetime | None
    fit_score: int | None
    fit_reason: str | None
    tags: list[str] | None
    status: JobStatus
    classification_status: ClassificationStatus


class RawPostingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _upsert_stmt(
        self, source: Source, source_job_id: str, payload: dict[str, Any], *, company_id: int
    ) -> Any:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        new_hash = hashlib.sha256(canonical.encode()).hexdigest()
        now = utcnow()
        stmt = mysql_insert(RawPosting).values(
            source=source,
            source_job_id=source_job_id,
            company_id=company_id,
            payload=payload,
            payload_hash=new_hash,
            fetched_at=now,
            last_seen_at=now,
        )
        c = RawPosting.__table__.c
        changed = c.payload_hash != new_hash
        # A list of tuples (not a dict) keeps this order. payload_hash goes LAST: MySQL applies
        # ODKU assignments left to right, so earlier IFs must still see the old hash.
        return stmt.on_duplicate_key_update(
            [
                ("last_seen_at", stmt.inserted.last_seen_at),
                ("company_id", stmt.inserted.company_id),
                ("payload", func.if_(changed, stmt.inserted.payload, c.payload)),
                ("processed_at", func.if_(changed, None, c.processed_at)),
                ("outcome", func.if_(changed, None, c.outcome)),
                ("filter_reason", func.if_(changed, None, c.filter_reason)),
                ("payload_hash", stmt.inserted.payload_hash),
            ]
        )

    async def upsert(
        self, source: Source, source_job_id: str, payload: dict[str, Any], *, company_id: int
    ) -> bool:
        result = cast(
            "CursorResult[Any]",
            await self._session.execute(
                self._upsert_stmt(source, source_job_id, payload, company_id=company_id)
            ),
        )
        # MySQL ODKU rowcount: 1 = inserted, 2 = updated (always 2 here: last_seen_at changes)
        return result.rowcount == 1


class CompanyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(
        self,
        name: str,
        normalized_name: str,
        ats_type: AtsType | None,
        ats_slug: str | None,
        active: bool = True,
    ) -> int:
        if ats_type is None or ats_slug is None:
            raise ValueError("companies without an ATS type and slug are not supported yet")
        stmt = mysql_insert(Company).values(
            name=name,
            normalized_name=normalized_name,
            ats_type=ats_type,
            ats_slug=ats_slug,
            active=active,
        )
        # LAST_INSERT_ID(id) makes lastrowid the existing id on update: one round trip, no SELECT
        stmt = stmt.on_duplicate_key_update(
            id=func.last_insert_id(Company.__table__.c.id),
            name=stmt.inserted.name,
            normalized_name=stmt.inserted.normalized_name,
            active=stmt.inserted.active,
        )
        result = cast("CursorResult[Any]", await self._session.execute(stmt))
        return int(result.lastrowid)


class SearchProfileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(self, p: SearchProfileConfig) -> None:
        values = {
            "keywords": p.keywords,
            "exclude_keywords": p.exclude_keywords,
            "seniority": p.seniority,
            "workplace": p.workplace,
            "min_salary": p.min_salary,
            "regions": p.regions,
            "max_years_experience": p.max_years_experience,
            "active": p.active,
        }
        stmt = mysql_insert(SearchProfile).values(name=p.name, **values)
        await self._session.execute(stmt.on_duplicate_key_update(**values))

    async def list_all(self) -> list[SearchProfileOut]:
        rows = await self._session.scalars(select(SearchProfile).order_by(SearchProfile.name))
        return [SearchProfileOut.model_validate(r) for r in rows]


class PipelineRunRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def start(self, source: Source) -> int:
        result = cast(
            "CursorResult[Any]",
            await self._session.execute(
                insert(PipelineRun).values(
                    source=source, status=RunStatus.RUNNING, started_at=utcnow()
                )
            ),
        )
        return int(result.lastrowid)

    async def finish(
        self,
        run_id: int,
        status: RunStatus,
        *,
        fetched: int = 0,
        inserted: int = 0,
        filtered: int = 0,
        classified: int = 0,
        errors: int = 0,
        error_message: str | None = None,
    ) -> None:
        await self._session.execute(
            update(PipelineRun)
            .where(PipelineRun.id == run_id)
            .values(
                status=status,
                finished_at=utcnow(),
                fetched=fetched,
                inserted=inserted,
                filtered=filtered,
                classified=classified,
                errors=errors,
                error_message=error_message,
            )
        )

    async def recent(self, limit: int) -> list[PipelineRunOut]:
        rows = await self._session.scalars(
            select(PipelineRun)
            .order_by(PipelineRun.started_at.desc(), PipelineRun.id.desc())
            .limit(limit)
        )
        return [PipelineRunOut.model_validate(r) for r in rows]


class JobFilters(BaseModel):
    q: str | None = Field(None, min_length=1, max_length=200)
    seniority: list[Seniority] = []
    workplace: list[WorkplaceType] = []
    status: JobStatus | None = None
    min_fit: int | None = Field(None, ge=0, le=100)
    min_salary: int | None = Field(None, ge=0)


class RankedJob(BaseModel):
    id: int
    company: str
    title: str
    location: str | None
    seniority: Seniority
    workplace_type: WorkplaceType
    status: JobStatus
    fit_score: int | None
    salary_min: int | None
    salary_max: int | None
    salary_currency: str | None
    tags: list[str] | None
    posted_at: UtcDatetime | None

    @field_validator("tags", mode="before")
    @classmethod
    def _parse_tags(cls, v: Any) -> Any:
        # raw text() rows return JSON columns as strings (and a stored JSON null as 'null')
        return json.loads(v) if isinstance(v, str) else v


# Answers: which classified jobs should I look at first? Optional filters (full-text q, seniority,
# workplace, status, min fit, min salary) are ANDed into the WHERE; user values are always bound
# parameters. Fit band (80+, 60-79, 40-59, <40) beats python/sql tag matches (0-2), which beat the
# exact fit_score, then newest, then id for a stable order. The band/JSON sort keys are computed,
# so no column index can serve the ORDER BY. The WHERE can use ix_jobs_classification_status, and
# q uses the ft_jobs_text FULLTEXT index; the other filters are applied to the remaining rows.
_RANKED_SQL = """
    SELECT j.id, c.name AS company, j.title, j.location, j.seniority, j.workplace_type,
           j.status, j.fit_score, j.salary_min, j.salary_max, j.salary_currency, j.tags,
           j.posted_at
    FROM jobs j
    JOIN companies c ON c.id = j.company_id
    WHERE {where}
    ORDER BY
        CASE WHEN j.fit_score >= 80 THEN 3 WHEN j.fit_score >= 60 THEN 2
             WHEN j.fit_score >= 40 THEN 1 ELSE 0 END DESC,
        COALESCE(JSON_CONTAINS(j.tags, '"python"'), 0)
            + COALESCE(JSON_CONTAINS(j.tags, '"sql"'), 0) DESC,
        j.fit_score DESC,
        j.posted_at DESC,
        j.id
    LIMIT :limit OFFSET :offset
"""


class JobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ranked(self, filters: JobFilters, limit: int, offset: int = 0) -> list[RankedJob]:
        where = ["j.classification_status = 'classified'"]
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if filters.q is not None:
            where.append("MATCH(j.title, j.description_text) AGAINST (:q IN NATURAL LANGUAGE MODE)")
            params["q"] = filters.q
        if filters.seniority:
            where.append("j.seniority IN :seniority")
            params["seniority"] = [v.value for v in filters.seniority]
        if filters.workplace:
            where.append("j.workplace_type IN :workplace")
            params["workplace"] = [v.value for v in filters.workplace]
        if filters.status is not None:
            where.append("j.status = :status")
            params["status"] = filters.status.value
        else:
            where.append("j.status <> 'hidden'")
        if filters.min_fit is not None:
            where.append("j.fit_score >= :min_fit")
            params["min_fit"] = filters.min_fit
        if filters.min_salary is not None:
            where.append("COALESCE(j.salary_max, j.salary_min) >= :min_salary")
            params["min_salary"] = filters.min_salary
        stmt = text(_RANKED_SQL.format(where=" AND ".join(where)))
        if filters.seniority:
            stmt = stmt.bindparams(bindparam("seniority", expanding=True))
        if filters.workplace:
            stmt = stmt.bindparams(bindparam("workplace", expanding=True))
        rows = await self._session.execute(stmt, params)
        return [RankedJob.model_validate(r._mapping) for r in rows]

    async def get(self, job_id: int) -> JobDetail | None:
        row = (
            await self._session.execute(
                select(
                    Job.id,
                    Company.name.label("company"),
                    Job.title,
                    Job.location,
                    Job.workplace_type,
                    Job.seniority,
                    Job.salary_min,
                    Job.salary_max,
                    Job.salary_currency,
                    Job.description_text,
                    Job.url,
                    Job.posted_at,
                    Job.fit_score,
                    Job.fit_reason,
                    Job.tags,
                    Job.status,
                    Job.classification_status,
                )
                .join(Company, Company.id == Job.company_id)
                .where(Job.id == job_id)
            )
        ).first()
        return JobDetail.model_validate(row._mapping) if row else None

    async def set_status(self, job_id: int, status: JobStatus) -> bool:
        job = await self._session.get(Job, job_id)
        if job is None:
            return False
        job.status = status
        await self._session.flush()
        return True

    async def has_application(self, job_id: int) -> bool:
        found = await self._session.scalar(
            select(Application.id).where(Application.job_id == job_id)
        )
        return found is not None


class ApplicationEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: ApplicationStatus | None
    to_status: ApplicationStatus
    occurred_at: UtcDatetime


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int | None
    company: str
    title: str
    url: str | None
    location: str | None
    status: ApplicationStatus
    applied_on: date
    salary_asked: int | None
    salary_currency: str | None
    cover_letter: str | None
    contact_name: str | None
    notes: str | None
    next_step: str | None
    next_step_date: date | None
    created_at: UtcDatetime
    updated_at: UtcDatetime


class ApplicationDetail(ApplicationOut):
    events: list[ApplicationEventOut]


class ApplicationExportRow(BaseModel):
    id: int
    company: str
    title: str
    location: str | None
    url: str | None
    status: ApplicationStatus
    applied_on: date
    salary_asked: int | None
    salary_currency: str | None
    contact_name: str | None
    next_step: str | None
    next_step_date: date | None
    source: str
    job_id: int | None
    last_change_at: UtcDatetime | None
    notes: str | None
    cover_letter: str | None


# Answers: what does the applications export (CSV) contain? One row per application, optionally
# filtered by status, newest application first. last_change_at is the latest status event; source
# tells jobs found by the radar from ones added by hand. Can use ix_applications_status_applied for
# the filter, the event lookup uses ix_application_events_app_time.
_EXPORT_SQL = """
    SELECT a.id, a.company, a.title, a.location, a.url, a.status, a.applied_on,
           a.salary_asked, a.salary_currency, a.contact_name, a.next_step, a.next_step_date,
           CASE WHEN a.job_id IS NOT NULL THEN 'jobradar' ELSE 'manual' END AS source,
           a.job_id, MAX(e.occurred_at) AS last_change_at, a.notes, a.cover_letter
    FROM applications a
    LEFT JOIN application_events e ON e.application_id = a.id
    {where}
    GROUP BY a.id
    ORDER BY a.applied_on DESC, a.id DESC
"""

_EDITABLE = frozenset(
    {
        "company",
        "title",
        "url",
        "location",
        "status",
        "applied_on",
        "salary_asked",
        "salary_currency",
        "cover_letter",
        "contact_name",
        "notes",
        "next_step",
        "next_step_date",
    }
)


class ApplicationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        job_id: int | None,
        company: str | None,
        title: str | None,
        url: str | None,
        location: str | None,
        status: ApplicationStatus,
        applied_on: date,
        salary_asked: int | None = None,
        salary_currency: str | None = None,
        cover_letter: str | None = None,
        contact_name: str | None = None,
        notes: str | None = None,
        next_step: str | None = None,
        next_step_date: date | None = None,
    ) -> int | None:
        """Return the new id, or None if job_id names no job. Flushes; the caller commits."""
        if job_id is not None:
            row = (
                await self._session.execute(
                    select(Job, Company.name)
                    .join(Company, Company.id == Job.company_id)
                    .where(Job.id == job_id)
                )
            ).first()
            if row is None:
                return None
            job, company = row
            title, url, location = job.title, job.url, job.location
            job.status = JobStatus.APPLIED
        if company is None or title is None:
            raise ValueError("company and title are required without a job")
        app = Application(
            job_id=job_id,
            company=company,
            title=title,
            url=url,
            location=location,
            status=status,
            applied_on=applied_on,
            salary_asked=salary_asked,
            salary_currency=salary_currency,
            cover_letter=cover_letter,
            contact_name=contact_name,
            notes=notes,
            next_step=next_step,
            next_step_date=next_step_date,
        )
        app.events.append(ApplicationEvent(from_status=None, to_status=status))
        self._session.add(app)
        await self._session.flush()
        return app.id

    async def get(self, app_id: int) -> ApplicationDetail | None:
        app = await self._session.get(
            Application, app_id, options=[selectinload(Application.events)]
        )
        if app is None:
            return None
        return ApplicationDetail(
            **ApplicationOut.model_validate(app).model_dump(),
            events=[ApplicationEventOut.model_validate(e) for e in app.events],
        )

    async def update(self, app_id: int, changes: dict[str, object]) -> bool:
        """Apply changes; a status change writes one event. Flushes; the caller commits."""
        if not changes.keys() <= _EDITABLE:
            raise ValueError(f"not editable: {sorted(changes.keys() - _EDITABLE)}")
        app = await self._session.get(Application, app_id)
        if app is None:
            return False
        old = app.status
        for key, value in changes.items():
            setattr(app, key, value)
        if app.status != old:
            self._session.add(
                ApplicationEvent(application_id=app.id, from_status=old, to_status=app.status)
            )
        await self._session.flush()
        return True

    async def delete(self, app_id: int) -> bool:
        """Delete it; the DB cascade drops its events. A linked job goes applied -> seen.

        Flushes; the caller commits.
        """
        app = await self._session.get(Application, app_id)
        if app is None:
            return False
        if app.job_id is not None:
            await self._session.execute(
                update(Job)
                .where(Job.id == app.job_id, Job.status == JobStatus.APPLIED)
                .values(status=JobStatus.SEEN)
            )
        # Core delete, not session.delete: the ORM would load and delete events itself.
        await self._session.execute(delete(Application).where(Application.id == app_id))
        await self._session.flush()
        return True

    async def export_rows(self, statuses: list[ApplicationStatus]) -> list[ApplicationExportRow]:
        stmt = text(_EXPORT_SQL.format(where="WHERE a.status IN :statuses" if statuses else ""))
        params: dict[str, Any] = {}
        if statuses:
            stmt = stmt.bindparams(bindparam("statuses", expanding=True))
            params["statuses"] = [s.value for s in statuses]
        rows = await self._session.execute(stmt, params)
        return [ApplicationExportRow.model_validate(r._mapping) for r in rows]

    async def list(
        self, statuses: list[ApplicationStatus], limit: int, offset: int
    ) -> list[ApplicationOut]:
        stmt = select(Application).order_by(Application.applied_on.desc(), Application.id.desc())
        if statuses:
            stmt = stmt.where(Application.status.in_(statuses))
        rows = await self._session.scalars(stmt.limit(limit).offset(offset))
        return [ApplicationOut.model_validate(r) for r in rows]
