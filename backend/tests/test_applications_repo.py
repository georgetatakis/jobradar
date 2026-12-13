from datetime import date

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.db.models import ApplicationEvent, ApplicationStatus, Job, JobStatus
from jobradar.db.repositories import ApplicationRepository, JobRepository
from tests.test_api_jobs import add_job

AS = ApplicationStatus


async def _manual(
    repo: ApplicationRepository,
    company: str = "Beta",
    applied_on: date = date(2026, 12, 1),
    status: ApplicationStatus = AS.APPLIED,
) -> int:
    app_id = await repo.create(
        job_id=None,
        company=company,
        title="Dev",
        url="https://x.test/1",
        location="Remote",
        status=status,
        applied_on=applied_on,
        notes="n",
    )
    assert app_id is not None
    return app_id


async def _event_count(s: AsyncSession, app_id: int) -> int:
    return (
        await s.scalar(
            select(func.count())
            .select_from(ApplicationEvent)
            .where(ApplicationEvent.application_id == app_id)
        )
    ) or 0


async def test_manual_create(session: AsyncSession) -> None:
    repo = ApplicationRepository(session)
    detail = await repo.get(await _manual(repo))
    assert detail is not None
    assert (detail.job_id, detail.company, detail.title, detail.notes) == (None, "Beta", "Dev", "n")
    assert detail.status == AS.APPLIED
    assert [(e.from_status, e.to_status) for e in detail.events] == [(None, AS.APPLIED)]


async def test_job_linked_create_copies_job(session: AsyncSession) -> None:
    job_id = await add_job(session)
    repo = ApplicationRepository(session)
    app_id = await repo.create(
        job_id=job_id,
        company=None,
        title=None,
        url=None,
        location=None,
        status=AS.APPLIED,
        applied_on=date(2026, 12, 2),
    )
    assert app_id is not None
    detail = await repo.get(app_id)
    assert detail is not None
    assert (detail.company, detail.title, detail.url, detail.location) == (
        "Acme",
        "Backend Engineer",
        "https://example.com/j1",
        "Berlin",
    )
    job = await session.get(Job, job_id)
    assert job is not None
    await session.refresh(job)
    assert job.status == JobStatus.APPLIED
    assert await JobRepository(session).has_application(job_id)


async def test_unknown_job_returns_none(session: AsyncSession) -> None:
    created = await ApplicationRepository(session).create(
        job_id=999999,
        company=None,
        title=None,
        url=None,
        location=None,
        status=AS.APPLIED,
        applied_on=date(2026, 12, 2),
    )
    assert created is None


async def test_duplicate_job_id_raises(session: AsyncSession) -> None:
    job_id = await add_job(session)
    repo = ApplicationRepository(session)

    async def create() -> int | None:
        return await repo.create(
            job_id=job_id,
            company=None,
            title=None,
            url=None,
            location=None,
            status=AS.APPLIED,
            applied_on=date(2026, 12, 2),
        )

    await create()
    with pytest.raises(IntegrityError):
        await create()


async def test_update_status_writes_one_event(session: AsyncSession) -> None:
    repo = ApplicationRepository(session)
    app_id = await _manual(repo)
    assert await repo.update(app_id, {"status": AS.SCREENING})
    detail = await repo.get(app_id)
    assert detail is not None
    assert [(e.from_status, e.to_status) for e in detail.events] == [
        (None, AS.APPLIED),
        (AS.APPLIED, AS.SCREENING),
    ]


async def test_update_same_status_or_notes_writes_no_event(session: AsyncSession) -> None:
    repo = ApplicationRepository(session)
    app_id = await _manual(repo)
    assert await repo.update(app_id, {"status": AS.APPLIED})
    assert await repo.update(app_id, {"notes": "changed"})
    assert await _event_count(session, app_id) == 1
    detail = await repo.get(app_id)
    assert detail is not None
    assert detail.notes == "changed"


async def test_update_missing_returns_false(session: AsyncSession) -> None:
    assert not await ApplicationRepository(session).update(999999, {"notes": "x"})


async def test_list_filter_and_order(session: AsyncSession) -> None:
    repo = ApplicationRepository(session)
    old = await _manual(repo, "Old", date(2026, 11, 1))
    new_a = await _manual(repo, "NewA", date(2026, 12, 5))
    new_b = await _manual(repo, "NewB", date(2026, 12, 5), AS.REJECTED)
    assert [a.id for a in await repo.list([], 10, 0)] == [new_b, new_a, old]
    assert [a.id for a in await repo.list([AS.APPLIED], 10, 0)] == [new_a, old]
    assert [a.id for a in await repo.list([], 1, 1)] == [new_a]


async def test_export_rows(session: AsyncSession) -> None:
    job_id = await add_job(session)
    repo = ApplicationRepository(session)
    manual = await _manual(repo, applied_on=date(2026, 12, 1))
    linked = await repo.create(
        job_id=job_id,
        company=None,
        title=None,
        url=None,
        location=None,
        status=AS.APPLIED,
        applied_on=date(2026, 12, 3),
    )
    await repo.update(manual, {"status": AS.OFFER})
    await session.flush()
    rows = await repo.export_rows([])
    assert [r.id for r in rows] == [linked, manual]
    assert [r.source for r in rows] == ["jobradar", "manual"]
    assert rows[0].company == "Acme"
    assert all(r.last_change_at is not None for r in rows)
    only = await repo.export_rows([AS.OFFER])
    assert [r.id for r in only] == [manual]
