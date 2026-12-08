from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.db.models import (
    AtsType,
    ClassificationStatus,
    Job,
    JobStatus,
    RawPosting,
    Seniority,
    Source,
    WorkplaceType,
)
from jobradar.db.repositories import (
    CompanyRepository,
    JobFilters,
    JobRepository,
    RawPostingRepository,
)

NOW = datetime(2026, 1, 1)


async def add_job(
    s: AsyncSession,
    key: str,
    fit: int | None,
    tags: list[str] | None = None,
    *,
    age_days: int = 0,
    status: ClassificationStatus = ClassificationStatus.CLASSIFIED,
    seniority: Seniority = Seniority.ENTRY,
    workplace: WorkplaceType = WorkplaceType.REMOTE,
    salary_min: int | None = None,
    salary_max: int | None = None,
    job_status: JobStatus = JobStatus.NEW,
    description: str = "d",
) -> None:
    cid = await CompanyRepository(s).upsert("Acme", "acme", AtsType.GREENHOUSE, "acme")
    await RawPostingRepository(s).upsert(Source.GREENHOUSE, key, {"k": key}, company_id=cid)
    raw_id = await s.scalar(select(RawPosting.id).where(RawPosting.source_job_id == key))
    assert raw_id is not None
    s.add(
        Job(
            raw_posting_id=raw_id,
            company_id=cid,
            dedupe_key=key.ljust(64, "x"),
            title=key,
            description_text=description,
            url="https://x",
            fit_score=fit,
            tags=tags,
            classification_status=status,
            posted_at=NOW - timedelta(days=age_days),
            seniority=seniority,
            workplace_type=workplace,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency="USD" if salary_min or salary_max else None,
            status=job_status,
        )
    )
    await s.flush()


async def titles(
    s: AsyncSession, limit: int = 50, filters: JobFilters | None = None, offset: int = 0
) -> list[str]:
    rows = await JobRepository(s).ranked(filters or JobFilters(), limit, offset)
    return [j.title for j in rows]


async def test_band_beats_tags(session: AsyncSession) -> None:
    await add_job(session, "low_tags", 79, ["python", "sql"])
    await add_job(session, "high_none", 85)
    assert await titles(session) == ["high_none", "low_tags"]


async def test_tags_beat_fit_score_within_band(session: AsyncSession) -> None:
    await add_job(session, "none95", 95)
    await add_job(session, "py90", 90, ["python"])
    await add_job(session, "both80", 80, ["python", "sql"])
    await add_job(session, "null_tags", 99, None)
    assert await titles(session) == ["both80", "py90", "null_tags", "none95"]


async def test_fit_then_newer_then_id(session: AsyncSession) -> None:
    await add_job(session, "fit70_old", 70, ["sql"], age_days=5)
    await add_job(session, "fit75", 75, ["sql"], age_days=9)
    await add_job(session, "fit70_new", 70, ["sql"], age_days=1)
    assert await titles(session) == ["fit75", "fit70_new", "fit70_old"]


async def test_excludes_unclassified_and_limits(session: AsyncSession) -> None:
    await add_job(session, "pending", 90, status=ClassificationStatus.PENDING)
    await add_job(session, "unclass", None, status=ClassificationStatus.UNCLASSIFIED)
    await add_job(session, "a", 50)
    await add_job(session, "b", 60)
    assert await titles(session) == ["b", "a"]
    assert await titles(session, limit=1) == ["b"]
    row = (await JobRepository(session).ranked(JobFilters(), 1))[0]
    assert (row.company, row.fit_score, row.tags) == ("Acme", 60, None)


async def test_seniority_list(session: AsyncSession) -> None:
    await add_job(session, "e", 50, seniority=Seniority.ENTRY)
    await add_job(session, "i", 51, seniority=Seniority.INTERN)
    await add_job(session, "s", 52, seniority=Seniority.SENIOR)
    f = JobFilters(seniority=[Seniority.ENTRY, Seniority.INTERN])
    assert sorted(await titles(session, filters=f)) == ["e", "i"]


async def test_workplace_list(session: AsyncSession) -> None:
    await add_job(session, "r", 50, workplace=WorkplaceType.REMOTE)
    await add_job(session, "h", 51, workplace=WorkplaceType.HYBRID)
    await add_job(session, "o", 52, workplace=WorkplaceType.ONSITE)
    f = JobFilters(workplace=[WorkplaceType.REMOTE, WorkplaceType.HYBRID])
    assert sorted(await titles(session, filters=f)) == ["h", "r"]


async def test_status_filter(session: AsyncSession) -> None:
    await add_job(session, "n", 50)
    await add_job(session, "hid", 51, job_status=JobStatus.HIDDEN)
    await add_job(session, "sav", 52, job_status=JobStatus.SAVED)
    assert sorted(await titles(session)) == ["n", "sav"]
    assert await titles(session, filters=JobFilters(status=JobStatus.HIDDEN)) == ["hid"]
    assert await titles(session, filters=JobFilters(status=JobStatus.SAVED)) == ["sav"]


async def test_min_fit_boundary(session: AsyncSession) -> None:
    await add_job(session, "f69", 69)
    await add_job(session, "f70", 70)
    assert await titles(session, filters=JobFilters(min_fit=70)) == ["f70"]


async def test_min_salary(session: AsyncSession) -> None:
    await add_job(session, "range", 50, salary_min=90_000, salary_max=130_000)
    await add_job(session, "max_ok", 51, salary_max=100_000)
    await add_job(session, "max_low", 52, salary_max=99_000)
    await add_job(session, "min_ok", 53, salary_min=120_000)
    await add_job(session, "min_low", 54, salary_min=80_000)
    await add_job(session, "none", 55)
    got = await titles(session, filters=JobFilters(min_salary=100_000))
    assert sorted(got) == ["max_ok", "min_ok", "range"]


async def test_q_matches_title_and_description(session: AsyncSession) -> None:
    await add_job(session, "kubernetes", 50)
    await add_job(session, "plain", 51, description="we deploy kubernetes clusters daily")
    await add_job(session, "other", 52, description="accounting spreadsheets")
    await session.commit()  # InnoDB applies FULLTEXT changes at COMMIT
    got = await titles(session, filters=JobFilters(q="kubernetes"))
    assert sorted(got) == ["kubernetes", "plain"]


async def test_q_sql_injection_is_inert(session: AsyncSession) -> None:
    await add_job(session, "a", 50)
    await session.commit()
    assert await titles(session, filters=JobFilters(q="x' OR 1=1 --")) == []


async def test_offset(session: AsyncSession) -> None:
    await add_job(session, "a", 50)
    await add_job(session, "b", 60)
    await add_job(session, "c", 70)
    assert await titles(session, limit=1, offset=1) == ["b"]


async def test_filters_are_anded(session: AsyncSession) -> None:
    await add_job(session, "hit", 80, workplace=WorkplaceType.REMOTE)
    await add_job(session, "low_fit", 40, workplace=WorkplaceType.REMOTE)
    await add_job(session, "onsite", 90, workplace=WorkplaceType.ONSITE)
    f = JobFilters(min_fit=50, workplace=[WorkplaceType.REMOTE])
    assert await titles(session, filters=f) == ["hit"]


async def test_new_fields(session: AsyncSession) -> None:
    await add_job(
        session,
        "x",
        50,
        seniority=Seniority.MID,
        workplace=WorkplaceType.HYBRID,
        salary_min=1,
        job_status=JobStatus.SAVED,
    )
    row = (await JobRepository(session).ranked(JobFilters(), 1))[0]
    assert (row.seniority, row.workplace_type, row.status, row.salary_currency) == (
        Seniority.MID,
        WorkplaceType.HYBRID,
        JobStatus.SAVED,
        "USD",
    )
    assert row.posted_at is not None and row.posted_at.tzinfo is not None
