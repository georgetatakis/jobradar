from datetime import datetime

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.db.models import (
    AtsType,
    ClassificationStatus,
    Job,
    RawPosting,
    Seniority,
    Source,
    WorkplaceType,
)
from jobradar.db.repositories import CompanyRepository, RawPostingRepository


async def add_job(
    s: AsyncSession,
    key: str = "j1",
    status: ClassificationStatus = ClassificationStatus.CLASSIFIED,
) -> int:
    cid = await CompanyRepository(s).upsert("Acme", "acme", AtsType.GREENHOUSE, "acme")
    await RawPostingRepository(s).upsert(Source.GREENHOUSE, key, {"k": key}, company_id=cid)
    raw_id = await s.scalar(select(RawPosting.id).where(RawPosting.source_job_id == key))
    assert raw_id is not None
    classified = status == ClassificationStatus.CLASSIFIED
    job = Job(
        raw_posting_id=raw_id,
        company_id=cid,
        dedupe_key=key.ljust(64, "x"),
        title="Backend Engineer",
        location="Berlin",
        workplace_type=WorkplaceType.REMOTE,
        seniority=Seniority.ENTRY,
        salary_min=50000,
        salary_max=70000,
        salary_currency="EUR",
        description_text="Python and SQL",
        url="https://example.com/j1",
        posted_at=datetime(2026, 1, 1, 12, 0),
        fit_score=82 if classified else None,
        fit_reason="Good match" if classified else None,
        tags=["python", "sql"] if classified else None,
        classification_status=status,
    )
    s.add(job)
    await s.flush()
    return job.id


async def test_get_job(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    job_id = await add_job(session)
    r = await api_client.get(f"/jobs/{job_id}")
    assert r.status_code == 200
    assert r.json() == {
        "id": job_id,
        "company": "Acme",
        "title": "Backend Engineer",
        "location": "Berlin",
        "workplace_type": "remote",
        "seniority": "entry",
        "salary_min": 50000,
        "salary_max": 70000,
        "salary_currency": "EUR",
        "description_text": "Python and SQL",
        "url": "https://example.com/j1",
        "posted_at": "2026-01-01T12:00:00Z",
        "fit_score": 82,
        "fit_reason": "Good match",
        "tags": ["python", "sql"],
        "status": "new",
        "classification_status": "classified",
    }


async def test_get_pending_job(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    job_id = await add_job(session, status=ClassificationStatus.PENDING)
    body = (await api_client.get(f"/jobs/{job_id}")).json()
    assert body["classification_status"] == "pending"
    assert body["fit_score"] is None


async def test_get_missing_job(api_client: httpx.AsyncClient) -> None:
    r = await api_client.get("/jobs/999999")
    assert r.status_code == 404
    assert r.json() == {"detail": "job not found"}


async def test_patch_status(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    job_id = await add_job(session)
    r = await api_client.patch(f"/jobs/{job_id}", json={"status": "saved"})
    assert r.status_code == 200
    assert r.json()["status"] == "saved"
    assert (await api_client.get(f"/jobs/{job_id}")).json()["status"] == "saved"


async def test_patch_missing_job(api_client: httpx.AsyncClient) -> None:
    r = await api_client.patch("/jobs/999999", json={"status": "seen"})
    assert r.status_code == 404
    assert r.json() == {"detail": "job not found"}


@pytest.mark.parametrize("body", [{"status": "archived"}, {}, {"status": "seen", "title": "x"}])
async def test_patch_invalid_body(
    session: AsyncSession, api_client: httpx.AsyncClient, body: dict[str, str]
) -> None:
    job_id = await add_job(session)
    assert (await api_client.patch(f"/jobs/{job_id}", json=body)).status_code == 422
