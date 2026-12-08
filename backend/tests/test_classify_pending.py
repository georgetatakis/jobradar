import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.db.models import ClassificationStatus, Job, Source
from jobradar.llm.client import LLMOutputError, OllamaUnavailableError
from jobradar.llm.schemas import Classification
from jobradar.pipeline import classify
from jobradar.pipeline.classify import ClassifyCounts, classify_pending
from jobradar.pipeline.process import process_pending
from tests.test_process import PROFILES, gh, seed


async def make_jobs(session: AsyncSession, n: int) -> list[Job]:
    await seed(
        session, *[(Source.GREENHOUSE, gh(str(i), loc=f"City{i}, NY")) for i in range(1, n + 1)]
    )
    await process_pending(session, Source.GREENHOUSE, PROFILES)
    return list((await session.execute(select(Job).order_by(Job.id))).scalars())


def mock_llm(monkeypatch: pytest.MonkeyPatch, outcomes: list[object]) -> None:
    it = iter(outcomes)

    async def fake(client: httpx.AsyncClient, model: str, job: Job) -> Classification:
        o = next(it)
        if isinstance(o, Exception):
            raise o
        assert isinstance(o, Classification)
        return o

    monkeypatch.setattr(classify, "classify_job", fake)


async def statuses(session: AsyncSession) -> list[ClassificationStatus]:
    session.expire_all()
    rows = (await session.execute(select(Job).order_by(Job.id))).scalars()
    return [j.classification_status for j in rows]


async def test_success_sets_fit_and_facts(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await make_jobs(session, 1)
    mock_llm(monkeypatch, [Classification(fit_score=80, fit_reason="good")])
    async with httpx.AsyncClient() as client:
        counts = await classify_pending(session, client, "m")
    assert counts == ClassifyCounts(classified=1)
    job = (await session.execute(select(Job))).scalar_one()
    assert job.classification_status == ClassificationStatus.CLASSIFIED
    assert (job.fit_score, job.fit_reason) == (80, "good")
    assert job.tags is not None and job.seniority is not None
    assert job.classified_at is not None


async def test_bad_output_continues(session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await make_jobs(session, 2)
    mock_llm(monkeypatch, [LLMOutputError("bad"), Classification(fit_score=50, fit_reason="ok")])
    async with httpx.AsyncClient() as client:
        counts = await classify_pending(session, client, "m")
    assert counts == ClassifyCounts(classified=1, unclassified=1)
    assert await statuses(session) == [
        ClassificationStatus.UNCLASSIFIED,
        ClassificationStatus.CLASSIFIED,
    ]


async def test_outage_stops_and_keeps_earlier(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await make_jobs(session, 3)
    mock_llm(
        monkeypatch,
        [Classification(fit_score=50, fit_reason="ok"), OllamaUnavailableError("down")],
    )
    async with httpx.AsyncClient() as client:
        counts = await classify_pending(session, client, "m")
    assert counts == ClassifyCounts(classified=1, stopped=True)
    assert await statuses(session) == [
        ClassificationStatus.CLASSIFIED,
        ClassificationStatus.PENDING,
        ClassificationStatus.PENDING,
    ]


async def test_already_classified_untouched(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    jobs = await make_jobs(session, 2)
    jobs[0].classification_status = ClassificationStatus.CLASSIFIED
    jobs[0].fit_score = 7
    await session.commit()
    mock_llm(monkeypatch, [Classification(fit_score=60, fit_reason="ok")])
    async with httpx.AsyncClient() as client:
        counts = await classify_pending(session, client, "m")
    assert counts == ClassifyCounts(classified=1)
    session.expire_all()
    first = (await session.execute(select(Job).order_by(Job.id))).scalars().first()
    assert first is not None and first.fit_score == 7
