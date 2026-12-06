import hashlib
import json
from typing import Any, cast

from sqlalchemy import CursorResult, func, insert, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.config import SearchProfileConfig
from jobradar.db.models import (
    AtsType,
    Company,
    PipelineRun,
    RawPosting,
    RunStatus,
    SearchProfile,
    Source,
)
from jobradar.db.session import utcnow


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
