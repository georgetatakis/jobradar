from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.config import DEFAULT_PROFILES_PATH, load_search_profiles
from jobradar.db.models import (
    AtsType,
    ClassificationStatus,
    Company,
    Job,
    Outcome,
    RawPosting,
    Source,
)
from jobradar.db.repositories import CompanyRepository, RawPostingRepository
from jobradar.pipeline.process import ProcessCounts, process_pending

PROFILES = load_search_profiles(DEFAULT_PROFILES_PATH)


def gh(job_id: str, title: str = "Backend Engineer", loc: str = "New York, NY") -> dict[str, Any]:
    return {
        "id": int(job_id),
        "title": title,
        "location": {"name": loc},
        "offices": [],
        "content": "<p>Build APIs.</p>",
        "absolute_url": f"https://example.com/{job_id}",
        "first_published": "2025-01-02T03:04:05-04:00",
    }


async def seed(session: AsyncSession, *rows: tuple[Source, dict[str, Any]]) -> int:
    company_id = await CompanyRepository(session).upsert(
        "Acme Inc", "acme", AtsType.GREENHOUSE, "acme"
    )
    repo = RawPostingRepository(session)
    for i, (source, payload) in enumerate(rows):
        await repo.upsert(source, str(payload.get("id", i)), payload, company_id=company_id)
    await session.commit()
    return company_id


async def outcomes(session: AsyncSession) -> dict[str, Any]:
    rows = (await session.execute(select(RawPosting).order_by(RawPosting.id))).scalars().all()
    return {r.source_job_id: (r.outcome, r.filter_reason, r.job_id) for r in rows}


async def test_process_outcomes(session: AsyncSession) -> None:
    await seed(
        session,
        (Source.GREENHOUSE, gh("1")),
        (Source.GREENHOUSE, gh("2", title="Senior Backend Engineer")),
        (Source.GREENHOUSE, gh("3", loc="London, UK")),
        (Source.GREENHOUSE, {"id": 4, "title": "Engineer"}),  # no url
        (Source.GREENHOUSE, gh("5")),  # same company/title/location as 1
    )
    counts = await process_pending(session, Source.GREENHOUSE, PROFILES)
    assert counts == ProcessCounts(jobs=1, duplicates=1, filtered=2, errors=1)

    out = await outcomes(session)
    jobs = (await session.execute(select(Job))).scalars().all()
    assert len(jobs) == 1
    job = jobs[0]
    assert job.classification_status == ClassificationStatus.PENDING
    assert out["1"] == (Outcome.JOB, None, job.id)
    assert out["5"] == (Outcome.DUPLICATE, None, job.id)
    assert out["2"] == (Outcome.FILTERED, "title: senior", None)
    assert out["3"] == (Outcome.FILTERED, "region: other (London, UK)", None)
    assert out["4"][0] == Outcome.ERROR
    assert (
        await session.execute(text("SELECT COUNT(*) FROM raw_postings WHERE processed_at IS NULL"))
    ).scalar_one() == 0

    again = await process_pending(session, Source.GREENHOUSE, PROFILES)
    assert again == ProcessCounts()


async def test_duplicate_across_sources(session: AsyncSession) -> None:
    await seed(session, (Source.GREENHOUSE, gh("1")))
    await process_pending(session, Source.GREENHOUSE, PROFILES)
    lever = {
        "id": "abc",
        "text": "Backend Engineer",
        "categories": {"location": "New York, NY"},
        "country": "US",
        "descriptionPlain": "Build APIs.",
        "hostedUrl": "https://jobs.lever.co/acme/abc",
        "createdAt": 1700000000000,
    }
    company_id = (await session.execute(select(Company.id))).scalar_one()
    await RawPostingRepository(session).upsert(Source.LEVER, "abc", lever, company_id=company_id)
    await session.commit()

    counts = await process_pending(session, Source.LEVER, PROFILES)
    assert counts == ProcessCounts(duplicates=1)
    first_job = (await session.execute(select(Job.id))).scalar_one()
    out = await outcomes(session)
    assert out["abc"] == (Outcome.DUPLICATE, None, first_job)


async def test_changed_payload_updates_job_in_place(session: AsyncSession) -> None:
    company_id = await seed(session, (Source.GREENHOUSE, gh("1")))
    await process_pending(session, Source.GREENHOUSE, PROFILES)
    job = (await session.execute(select(Job))).scalar_one()
    key, job_id = job.dedupe_key, job.id
    job.classification_status = ClassificationStatus.CLASSIFIED
    await session.commit()

    new = gh("1", title="Senior Backend Engineer")  # would be filtered if re-checked
    await RawPostingRepository(session).upsert(Source.GREENHOUSE, "1", new, company_id=company_id)
    await session.commit()
    counts = await process_pending(session, Source.GREENHOUSE, PROFILES)

    assert counts == ProcessCounts(jobs=1)
    session.expire_all()
    job = (await session.execute(select(Job))).scalar_one()
    assert (job.id, job.dedupe_key) == (job_id, key)
    assert job.title == "Senior Backend Engineer"
    assert job.classification_status == ClassificationStatus.PENDING
