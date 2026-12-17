import csv
import io
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.db.models import Application, ApplicationEvent
from tests.test_api_jobs import add_job

CSV_HEADER = [
    "id",
    "company",
    "title",
    "location",
    "url",
    "status",
    "applied_on",
    "salary_asked",
    "salary_currency",
    "contact_name",
    "next_step",
    "next_step_date",
    "source",
    "job_id",
    "last_change_at",
    "notes",
    "cover_letter",
]


async def create(c: httpx.AsyncClient, **body: Any) -> dict[str, Any]:
    body.setdefault("company", "Initech")
    body.setdefault("title", "Python Dev")
    r = await c.post("/applications", json=body)
    assert r.status_code == 201, r.text
    data: dict[str, Any] = r.json()
    return data


async def counts(s: AsyncSession) -> tuple[int, int]:
    apps = await s.scalar(select(func.count()).select_from(Application))
    events = await s.scalar(select(func.count()).select_from(ApplicationEvent))
    assert apps is not None and events is not None
    return apps, events


async def test_manual_create(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    data = await create(api_client, url="https://x.io/1", location="Remote", salary_asked=40000)
    assert data["job_id"] is None
    assert data["company"] == "Initech"
    assert data["url"] == "https://x.io/1"
    assert data["salary_asked"] == 40000
    assert data["status"] == "applied"
    assert data["applied_on"] == datetime.now(UTC).date().isoformat()
    assert len(data["events"]) == 1
    assert data["events"][0]["from_status"] is None
    assert data["events"][0]["to_status"] == "applied"


async def test_create_from_job(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    job_id = await add_job(session)
    data = await create(api_client, job_id=job_id, company=None, title=None)
    assert data["job_id"] == job_id
    assert (data["company"], data["title"]) == ("Acme", "Backend Engineer")
    assert data["url"] == "https://example.com/j1"
    assert data["location"] == "Berlin"
    job = (await api_client.get(f"/jobs/{job_id}")).json()
    assert job["status"] == "applied"


async def test_duplicate_job_conflicts(
    session: AsyncSession, api_client: httpx.AsyncClient
) -> None:
    job_id = await add_job(session)
    await session.commit()
    await create(api_client, job_id=job_id, company=None, title=None)
    r = await api_client.post("/applications", json={"job_id": job_id})
    assert r.status_code == 409
    assert await counts(session) == (1, 1)


async def test_create_errors(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    job_id = await add_job(session)
    post = api_client.post
    assert (await post("/applications", json={"job_id": 999999})).status_code == 404
    assert (await post("/applications", json={"job_id": job_id, "company": "X"})).status_code == 422
    assert (await post("/applications", json={})).status_code == 422
    assert (await post("/applications", json={"company": "X"})).status_code == 422
    base = {"company": "X", "title": "Y"}
    bad_url = {**base, "url": "javascript:alert(1)"}
    assert (await post("/applications", json=bad_url)).status_code == 422
    assert (await post("/applications", json={**base, "salary_currency": "eur"})).status_code == 422
    assert (await post("/applications", json={**base, "bogus": 1})).status_code == 422
    assert (await post("/applications", json={**base, "url": "HTTPS://ok.io"})).status_code == 201


async def test_patch_status_writes_event(
    session: AsyncSession, api_client: httpx.AsyncClient
) -> None:
    app_id = (await create(api_client))["id"]
    r = await api_client.patch(f"/applications/{app_id}", json={"status": "interviewing"})
    assert r.status_code == 200
    events = r.json()["events"]
    assert len(events) == 2
    assert (events[1]["from_status"], events[1]["to_status"]) == ("applied", "interviewing")


async def test_patch_same_status_and_notes_write_no_event(
    session: AsyncSession, api_client: httpx.AsyncClient
) -> None:
    app_id = (await create(api_client))["id"]
    r = await api_client.patch(f"/applications/{app_id}", json={"status": "applied"})
    assert len(r.json()["events"]) == 1
    r = await api_client.patch(f"/applications/{app_id}", json={"notes": "called them"})
    assert r.json()["notes"] == "called them"
    assert len(r.json()["events"]) == 1
    r = await api_client.patch(f"/applications/{app_id}", json={"notes": None})
    assert r.json()["notes"] is None


async def test_patch_extra_fields(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    app_id = (await create(api_client))["id"]
    changes = {
        "contact_name": "Jane",
        "salary_asked": 55000,
        "salary_currency": "EUR",
        "cover_letter": "Dear team",
        "applied_on": "2026-02-03",
        "next_step": "Call",
        "next_step_date": "2026-03-01",
    }
    r = await api_client.patch(f"/applications/{app_id}", json=changes)
    assert r.status_code == 200
    body = r.json()
    assert {k: body[k] for k in changes} == changes


async def test_patch_errors(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    app_id = (await create(api_client))["id"]
    url = f"/applications/{app_id}"
    assert (await api_client.patch(url, json={"status": None})).status_code == 422
    assert (await api_client.patch(url, json={"applied_on": None})).status_code == 422
    assert (await api_client.patch(url, json={"company": None})).status_code == 422
    assert (await api_client.patch(url, json={"title": None})).status_code == 422
    assert (await api_client.patch(url, json={"title": "  "})).status_code == 422
    assert (await api_client.patch(url, json={"url": "javascript:x"})).status_code == 422
    assert (await api_client.patch("/applications/999999", json={"notes": "x"})).status_code == 404


async def test_patch_job_fields_on_manual(
    session: AsyncSession, api_client: httpx.AsyncClient
) -> None:
    app_id = (await create(api_client))["id"]
    changes = {
        "company": "Globex",
        "title": "Data Engineer",
        "url": "https://globex.io/1",
        "location": "Lisbon",
    }
    r = await api_client.patch(f"/applications/{app_id}", json=changes)
    assert r.status_code == 200
    got = (await api_client.get(f"/applications/{app_id}")).json()
    assert {k: got[k] for k in changes} == changes
    r = await api_client.patch(f"/applications/{app_id}", json={"url": None, "location": None})
    assert (r.json()["url"], r.json()["location"]) == (None, None)


async def test_patch_job_fields_on_linked_rejected(
    session: AsyncSession, api_client: httpx.AsyncClient
) -> None:
    job_id = await add_job(session)
    app_id = (await create(api_client, job_id=job_id, company=None, title=None))["id"]
    r = await api_client.patch(f"/applications/{app_id}", json={"title": "Hacked"})
    assert r.status_code == 422
    assert "come from the job" in r.json()["detail"]
    got = (await api_client.get(f"/applications/{app_id}")).json()
    assert got["title"] == "Backend Engineer"
    r = await api_client.patch(f"/applications/{app_id}", json={"notes": "ok"})
    assert r.status_code == 200


async def test_get_one(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    app_id = (await create(api_client))["id"]
    await api_client.patch(f"/applications/{app_id}", json={"status": "screening"})
    await api_client.patch(f"/applications/{app_id}", json={"status": "offer"})
    r = await api_client.get(f"/applications/{app_id}")
    assert r.status_code == 200
    assert [e["to_status"] for e in r.json()["events"]] == ["applied", "screening", "offer"]
    assert (await api_client.get("/applications/999999")).status_code == 404


async def test_list_filter_and_order(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    a = await create(api_client, company="A", applied_on="2026-01-01")
    b = await create(api_client, company="B", applied_on="2026-03-01", status="rejected")
    c = await create(api_client, company="C", applied_on="2026-02-01", status="offer")
    r = await api_client.get("/applications")
    assert [i["id"] for i in r.json()["items"]] == [b["id"], c["id"], a["id"]]
    assert (r.json()["limit"], r.json()["offset"]) == (100, 0)
    r = await api_client.get("/applications", params={"status": "offer"})
    assert [i["id"] for i in r.json()["items"]] == [c["id"]]
    r = await api_client.get("/applications", params=[("status", "offer"), ("status", "rejected")])
    assert [i["id"] for i in r.json()["items"]] == [b["id"], c["id"]]
    assert (await api_client.get("/applications", params={"limit": 501})).status_code == 422


def parse_csv(text: str) -> list[list[str]]:
    assert text.startswith("﻿")
    return list(csv.reader(io.StringIO(text.removeprefix("﻿"))))


async def test_export_csv(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    job_id = await add_job(session)
    await create(api_client, job_id=job_id, company=None, title=None)
    await create(
        api_client,
        company='=HYPERLINK("http://evil")',
        title="Dev, Python",
        status="rejected",
        notes="line1\nline2",
    )
    r = await api_client.get("/applications/export.csv")
    assert r.status_code == 200
    assert r.headers["content-type"] == "text/csv; charset=utf-8"
    day = datetime.now(UTC).date().isoformat()
    assert r.headers["content-disposition"] == f'attachment; filename="applications-{day}.csv"'
    rows = parse_csv(r.text)
    assert rows[0] == CSV_HEADER
    assert len(rows) == 3
    recs = [dict(zip(CSV_HEADER, row, strict=True)) for row in rows[1:]]
    by_source = {rec["source"]: rec for rec in recs}
    assert set(by_source) == {"jobradar", "manual"}
    assert by_source["jobradar"]["job_id"] == str(job_id)
    assert by_source["jobradar"]["company"] == "Acme"
    assert by_source["manual"]["job_id"] == ""
    assert by_source["manual"]["company"] == '\'=HYPERLINK("http://evil")'
    assert by_source["manual"]["title"] == "Dev, Python"
    assert by_source["manual"]["notes"] == "line1\nline2"
    assert all(rec["last_change_at"] for rec in recs)

    r = await api_client.get("/applications/export.csv", params={"status": "rejected"})
    rows = parse_csv(r.text)
    assert len(rows) == 2
    assert rows[1][CSV_HEADER.index("status")] == "rejected"


async def test_job_patch_rules(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    job_id = await add_job(session)
    r = await api_client.patch(f"/jobs/{job_id}", json={"status": "applied"})
    assert r.status_code == 422
    await create(api_client, job_id=job_id, company=None, title=None)
    r = await api_client.patch(f"/jobs/{job_id}", json={"status": "saved"})
    assert r.status_code == 409


async def test_delete_manual_removes_events(
    session: AsyncSession, api_client: httpx.AsyncClient
) -> None:
    data = await create(api_client)
    await api_client.patch(f"/applications/{data['id']}", json={"status": "screening"})
    keep = await create(api_client, company="Other")
    await session.commit()
    assert await counts(session) == (2, 3)
    r = await api_client.delete(f"/applications/{data['id']}")
    assert r.status_code == 204
    assert r.content == b""
    assert (await api_client.get(f"/applications/{data['id']}")).status_code == 404
    ids = [a["id"] for a in (await api_client.get("/applications")).json()["items"]]
    assert ids == [keep["id"]]
    session.expire_all()
    assert await counts(session) == (1, 1)


async def test_delete_linked_resets_job_status(
    session: AsyncSession, api_client: httpx.AsyncClient
) -> None:
    job_id = await add_job(session)
    await session.commit()
    app = await create(api_client, job_id=job_id, company=None, title=None)
    assert (await api_client.delete(f"/applications/{app['id']}")).status_code == 204
    assert (await api_client.get(f"/jobs/{job_id}")).json()["status"] == "seen"
    r = await api_client.patch(f"/jobs/{job_id}", json={"status": "saved"})
    assert r.status_code == 200
    assert r.json()["status"] == "saved"
    again = await create(api_client, job_id=job_id, company=None, title=None)
    assert again["id"] != app["id"]
    assert (await api_client.get(f"/jobs/{job_id}")).json()["status"] == "applied"


async def test_delete_unknown_404(session: AsyncSession, api_client: httpx.AsyncClient) -> None:
    r = await api_client.delete("/applications/999999")
    assert r.status_code == 404
    assert r.json() == {"detail": "application not found"}
