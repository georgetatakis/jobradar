import logging

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.config import SearchProfileConfig
from jobradar.db.models import (
    ClassificationStatus,
    Company,
    Job,
    Outcome,
    RawPosting,
    Source,
)
from jobradar.db.session import utcnow
from jobradar.pipeline.normalize import NormalizedPosting, dedupe_key, normalize
from jobradar.pipeline.prefilter import prefilter

logger = logging.getLogger(__name__)

BATCH_SIZE = 500


class ProcessCounts(BaseModel):
    jobs: int = 0
    duplicates: int = 0
    filtered: int = 0
    errors: int = 0


def _apply(job: Job, n: NormalizedPosting) -> None:
    job.title = n.title
    job.location = n.location
    job.workplace_type = n.workplace_type
    job.description_text = n.description_text
    job.url = n.url
    job.posted_at = n.posted_at


async def _process_row(
    session: AsyncSession,
    raw: RawPosting,
    company_name: str,
    profiles: list[SearchProfileConfig],
) -> Outcome:
    try:
        n = normalize(raw.source, raw.payload)
    except ValueError as exc:
        logger.error("normalize failed for raw_posting %d: %s", raw.id, exc)
        return Outcome.ERROR

    existing = await session.get(Job, raw.job_id) if raw.job_id is not None else None
    if existing is not None and existing.raw_posting_id == raw.id:
        # shortcut: changed postings that already became a job are updated in place, not
        # re-filtered or re-deduped; revisit if that keeps bad jobs
        _apply(existing, n)
        existing.classification_status = ClassificationStatus.PENDING
        return Outcome.JOB

    reason = prefilter(n, profiles)
    if reason:
        raw.filter_reason = reason
        raw.job_id = None
        return Outcome.FILTERED

    key = dedupe_key(company_name, n.title, n.location)
    dup = (await session.execute(select(Job.id).where(Job.dedupe_key == key))).scalar_one_or_none()
    if dup is not None:
        raw.job_id = dup
        return Outcome.DUPLICATE

    job = Job(
        raw_posting_id=raw.id,
        company_id=raw.company_id,
        dedupe_key=key,
        title=n.title,
        location=n.location,
        workplace_type=n.workplace_type,
        description_text=n.description_text,
        url=n.url,
        posted_at=n.posted_at,
    )
    session.add(job)
    await session.flush()  # later rows in the batch dedupe against it
    raw.job_id = job.id
    return Outcome.JOB


async def process_pending(
    session: AsyncSession, source: Source, profiles: list[SearchProfileConfig]
) -> ProcessCounts:
    counts = ProcessCounts()
    tally = {
        Outcome.JOB: "jobs",
        Outcome.DUPLICATE: "duplicates",
        Outcome.FILTERED: "filtered",
        Outcome.ERROR: "errors",
    }
    while True:
        rows = (
            await session.execute(
                select(RawPosting, Company.normalized_name)
                .join(Company, Company.id == RawPosting.company_id)
                .where(
                    RawPosting.source == source,
                    RawPosting.processed_at.is_(None),
                    RawPosting.company_id.is_not(None),
                )
                .order_by(RawPosting.id)
                .limit(BATCH_SIZE)
            )
        ).all()
        if not rows:
            return counts
        for raw, company_name in rows:
            outcome = await _process_row(session, raw, company_name, profiles)
            raw.outcome = outcome
            raw.processed_at = utcnow()
            if outcome != Outcome.FILTERED:
                raw.filter_reason = None
            name = tally[outcome]
            setattr(counts, name, getattr(counts, name) + 1)
        await session.commit()
