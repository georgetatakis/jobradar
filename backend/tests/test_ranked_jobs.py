from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.db.models import AtsType, ClassificationStatus, Job, RawPosting, Source
from jobradar.db.repositories import CompanyRepository, JobRepository, RawPostingRepository

NOW = datetime(2026, 1, 1)


async def add_job(
    s: AsyncSession,
    key: str,
    fit: int | None,
    tags: list[str] | None = None,
    *,
    age_days: int = 0,
    status: ClassificationStatus = ClassificationStatus.CLASSIFIED,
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
            description_text="d",
            url="https://x",
            fit_score=fit,
            tags=tags,
            classification_status=status,
            posted_at=NOW - timedelta(days=age_days),
        )
    )
    await s.flush()


async def titles(s: AsyncSession, limit: int = 50) -> list[str]:
    return [j.title for j in await JobRepository(s).ranked(limit)]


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
    row = (await JobRepository(session).ranked(1))[0]
    assert (row.company, row.fit_score, row.tags) == ("Acme", 60, None)
