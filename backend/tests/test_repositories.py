from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.dialects import mysql
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.db.models import AtsType, Company, Outcome, PipelineRun, RawPosting, RunStatus, Source
from jobradar.db.repositories import (
    CompanyRepository,
    PipelineRunRepository,
    RawPostingRepository,
)
from jobradar.db.session import utcnow

PAST = datetime(2000, 1, 1)


async def _raw(s: AsyncSession) -> RawPosting:
    return (await s.execute(select(RawPosting))).scalar_one()


async def test_raw_upsert_unchanged_keeps_processed(session: AsyncSession) -> None:
    repo = RawPostingRepository(session)
    assert await repo.upsert(Source.GREENHOUSE, "1", {"a": 1}) is True
    await session.execute(
        update(RawPosting).values(processed_at=PAST, outcome=Outcome.JOB, last_seen_at=PAST)
    )
    assert await repo.upsert(Source.GREENHOUSE, "1", {"a": 1}) is False
    assert (await session.scalar(select(func.count()).select_from(RawPosting))) == 1
    row = await _raw(session)
    assert row.last_seen_at > PAST + timedelta(days=1)
    assert row.processed_at == PAST
    assert row.outcome == Outcome.JOB


async def test_raw_upsert_changed_resets_processing(session: AsyncSession) -> None:
    repo = RawPostingRepository(session)
    await repo.upsert(Source.GREENHOUSE, "1", {"a": 1})
    old_hash = (await _raw(session)).payload_hash
    await session.execute(update(RawPosting).values(processed_at=PAST, outcome=Outcome.JOB))
    assert await repo.upsert(Source.GREENHOUSE, "1", {"a": 2}) is False
    session.expire_all()
    row = await _raw(session)
    assert row.payload == {"a": 2}
    assert row.payload_hash != old_hash
    assert row.processed_at is None
    assert row.outcome is None


async def test_raw_hash_is_key_order_independent(session: AsyncSession) -> None:
    repo = RawPostingRepository(session)
    await repo.upsert(Source.GREENHOUSE, "1", {"a": 1, "b": 2})
    await session.execute(update(RawPosting).values(processed_at=PAST))
    await repo.upsert(Source.GREENHOUSE, "1", {"b": 2, "a": 1})
    assert (await _raw(session)).processed_at == PAST


def test_raw_upsert_assigns_payload_hash_last() -> None:
    sql = str(
        RawPostingRepository(None)  # type: ignore[arg-type]
        ._upsert_stmt(Source.GREENHOUSE, "1", {})
        .compile(dialect=mysql.dialect())
    )
    assignments = sql.split("ON DUPLICATE KEY UPDATE")[1]
    assert assignments.rindex("payload_hash =") > assignments.rindex("outcome =")


async def test_company_upsert_returns_same_id(session: AsyncSession) -> None:
    repo = CompanyRepository(session)
    first = await repo.upsert("Acme", "acme", AtsType.GREENHOUSE, "acme")
    again = await repo.upsert("Acme Inc", "acme", AtsType.GREENHOUSE, "acme")
    assert first == again
    assert (await session.scalar(select(Company.name).where(Company.id == first))) == "Acme Inc"


async def test_company_upsert_requires_ats(session: AsyncSession) -> None:
    with pytest.raises(ValueError):
        await CompanyRepository(session).upsert("Acme", "acme", None, None)


async def test_pipeline_run_lifecycle(session: AsyncSession) -> None:
    repo = PipelineRunRepository(session)
    run_id = await repo.start(Source.GREENHOUSE)
    run = (await session.execute(select(PipelineRun))).scalar_one()
    assert run.status == RunStatus.RUNNING
    assert run.finished_at is None
    assert run.started_at <= utcnow()
    await repo.finish(run_id, RunStatus.PARTIAL, fetched=5, inserted=3, errors=1, error_message="x")
    session.expire_all()
    run = (await session.execute(select(PipelineRun))).scalar_one()
    assert (run.status, run.fetched, run.inserted, run.errors, run.error_message) == (
        RunStatus.PARTIAL,
        5,
        3,
        1,
        "x",
    )
    assert run.finished_at is not None


async def test_company_upsert_identical_is_noop_with_same_id(session: AsyncSession) -> None:
    repo = CompanyRepository(session)
    first = await repo.upsert("Acme", "acme", AtsType.GREENHOUSE, "acme")
    again = await repo.upsert("Acme", "acme", AtsType.GREENHOUSE, "acme")
    assert first == again
    assert (await session.scalar(select(func.count()).select_from(Company))) == 1


async def test_company_upsert_different_companies_get_different_ids(
    session: AsyncSession,
) -> None:
    repo = CompanyRepository(session)
    a = await repo.upsert("Acme", "acme", AtsType.GREENHOUSE, "acme")
    b = await repo.upsert("Beta", "beta", AtsType.GREENHOUSE, "beta")
    assert a != b
