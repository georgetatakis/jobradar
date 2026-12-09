from datetime import datetime

import httpx
import pytest
from sqlalchemy import select, text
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
from jobradar.db.repositories import CompanyRepository, RawPostingRepository


async def add_job(
    s: AsyncSession,
    key: str = "j1",
    status: ClassificationStatus = ClassificationStatus.CLASSIFIED,
    *,
    fit_score: int = 82,
    workplace: WorkplaceType = WorkplaceType.REMOTE,
    seniority: Seniority = Seniority.ENTRY,
    job_status: JobStatus = JobStatus.NEW,
    title: str = "Backend Engineer",
    description: str = "Python and SQL",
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
        title=title,
        location="Berlin",
        workplace_type=workplace,
        seniority=seniority,
        status=job_status,
        salary_min=50000,
        salary_max=70000,
        salary_currency="EUR",
        description_text=description,
        url="https://example.com/j1",
        posted_at=datetime(2026, 1, 1, 12, 0),
        fit_score=fit_score if classified else None,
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


async def test_list_jobs(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    job_id = await add_job(session)
    r = await api_client.get("/jobs")
    assert r.status_code == 200
    assert r.json() == {
        "items": [
            {
                "id": job_id,
                "company": "Acme",
                "title": "Backend Engineer",
                "location": "Berlin",
                "seniority": "entry",
                "workplace_type": "remote",
                "status": "new",
                "fit_score": 82,
                "salary_min": 50000,
                "salary_max": 70000,
                "salary_currency": "EUR",
                "tags": ["python", "sql"],
                "posted_at": "2026-01-01T12:00:00Z",
            }
        ],
        "limit": 50,
        "offset": 0,
    }


async def test_list_jobs_repeated_params(
    session: AsyncSession, api_client: httpx.AsyncClient
) -> None:
    await add_job(session, "a", workplace=WorkplaceType.REMOTE)
    await add_job(session, "b", workplace=WorkplaceType.HYBRID)
    await add_job(session, "c", workplace=WorkplaceType.ONSITE)
    r = await api_client.get("/jobs", params=[("workplace", "remote"), ("workplace", "hybrid")])
    assert r.status_code == 200
    assert {i["workplace_type"] for i in r.json()["items"]} == {"remote", "hybrid"}


async def test_list_jobs_hidden(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    visible = await add_job(session, "a")
    hidden = await add_job(session, "b", job_status=JobStatus.HIDDEN)
    default = await api_client.get("/jobs")
    assert [i["id"] for i in default.json()["items"]] == [visible]
    only_hidden = await api_client.get("/jobs", params={"status": "hidden"})
    assert [i["id"] for i in only_hidden.json()["items"]] == [hidden]


async def test_list_jobs_paging(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    await add_job(session, "a", fit_score=90)
    second = await add_job(session, "b", fit_score=50)
    r = await api_client.get("/jobs", params={"limit": 1, "offset": 1})
    body = r.json()
    assert [i["id"] for i in body["items"]] == [second]
    assert (body["limit"], body["offset"]) == (1, 1)


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"seniority": "boss"},
        {"workplace": "moon"},
        {"status": "archived"},
        {"min_fit": 101},
        {"min_salary": -1},
        {"q": ""},
    ],
)
async def test_list_jobs_invalid_params(
    api_client: httpx.AsyncClient, params: dict[str, str | int]
) -> None:
    assert (await api_client.get("/jobs", params=params)).status_code == 422


async def test_list_jobs_openapi(api_client: httpx.AsyncClient) -> None:
    op = (await api_client.get("/openapi.json")).json()["paths"]["/jobs"]["get"]
    params = {p["name"]: p for p in op["parameters"]}
    assert set(params) == {
        "q",
        "seniority",
        "workplace",
        "status",
        "min_fit",
        "min_salary",
        "limit",
        "offset",
    }
    assert params["seniority"]["schema"]["type"] == "array"


INJECTION_Q = [
    ("zzzq'; DROP TABLE jobs; --", False),
    ("nomatch' OR '1'='1", False),
    ("nomatch' OR 'abc'='abc' -- ", False),
    ("zzzq' UNION SELECT id FROM jobs -- ", False),
    ("backend' OR '1'='1", True),
    ("backend'; DELETE FROM jobs WHERE '1'='1", True),
]
INJECTION_WORKPLACE = [
    [("workplace", "remote'; DROP TABLE jobs; --")],
    [("workplace", "remote' OR '1'='1")],
    [("workplace", "remote"), ("workplace", "hybrid') OR ('1'='1")],
]


async def _injection_setup(session: AsyncSession) -> tuple[int, int, int]:
    backend = await add_job(
        session, "inj1", title="Backend Engineer", description="Python services"
    )
    frontend = await add_job(
        session, "inj2", title="Frontend Developer", description="React components"
    )
    await session.commit()  # InnoDB applies FULLTEXT changes at COMMIT
    before = await session.scalar(text("SELECT COUNT(*) FROM jobs"))
    assert before is not None
    return backend, frontend, before


async def _assert_intact(session: AsyncSession, ids: tuple[int, int], before: int) -> None:
    assert await session.scalar(text("SELECT COUNT(*) FROM jobs")) == before
    found = (await session.scalars(select(Job.id).where(Job.id.in_(ids)))).all()
    assert sorted(found) == sorted(ids)


@pytest.mark.parametrize(("q", "matches_backend"), INJECTION_Q)
async def test_q_sql_injection_is_inert(
    session: AsyncSession, api_client: httpx.AsyncClient, q: str, matches_backend: bool
) -> None:
    backend, frontend, before = await _injection_setup(session)
    r = await api_client.get("/jobs", params={"q": q})
    assert r.status_code == 200, r.text
    assert [i["id"] for i in r.json()["items"]] == ([backend] if matches_backend else [])
    await _assert_intact(session, (backend, frontend), before)


@pytest.mark.parametrize("params", INJECTION_WORKPLACE)
async def test_workplace_sql_injection_rejected(
    session: AsyncSession, api_client: httpx.AsyncClient, params: list[tuple[str, str]]
) -> None:
    backend, frontend, before = await _injection_setup(session)
    r = await api_client.get("/jobs", params=params)
    assert r.status_code == 422, r.text
    await _assert_intact(session, (backend, frontend), before)
