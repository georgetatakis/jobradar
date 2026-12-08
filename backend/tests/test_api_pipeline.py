from datetime import datetime

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.db.models import PipelineRun, RunStatus, Source


async def _add_runs(session: AsyncSession) -> None:
    session.add_all(
        [
            PipelineRun(
                source=Source.GREENHOUSE,
                status=RunStatus.SUCCESS,
                started_at=datetime(2026, 1, 1, 10, 0),
                finished_at=datetime(2026, 1, 1, 10, 5),
                fetched=10,
                inserted=4,
                filtered=3,
                classified=2,
                errors=1,
                error_message="boom",
            ),
            PipelineRun(
                source=Source.LEVER, status=RunStatus.RUNNING, started_at=datetime(2026, 1, 3)
            ),
            PipelineRun(
                source=Source.ASHBY, status=RunStatus.FAILED, started_at=datetime(2026, 1, 2)
            ),
        ]
    )
    await session.flush()


async def test_runs_newest_first_and_limit(
    api_client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _add_runs(session)
    body = (await api_client.get("/pipeline/runs")).json()
    assert [r["source"] for r in body] == ["lever", "ashby", "greenhouse"]
    body = (await api_client.get("/pipeline/runs", params={"limit": 2})).json()
    assert [r["source"] for r in body] == ["lever", "ashby"]


async def test_runs_limit_out_of_range(api_client: httpx.AsyncClient) -> None:
    for limit in (0, 101):
        response = await api_client.get("/pipeline/runs", params={"limit": limit})
        assert response.status_code == 422


async def test_runs_utc_and_null_finished(
    api_client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _add_runs(session)
    first = (await api_client.get("/pipeline/runs")).json()[0]
    assert first["started_at"].endswith("Z")
    assert first["finished_at"] is None


async def test_runs_item_shape(api_client: httpx.AsyncClient, session: AsyncSession) -> None:
    await _add_runs(session)
    last = (await api_client.get("/pipeline/runs")).json()[-1]
    assert last == {
        "id": last["id"],
        "source": "greenhouse",
        "status": "success",
        "started_at": "2026-01-01T10:00:00Z",
        "finished_at": "2026-01-01T10:05:00Z",
        "fetched": 10,
        "inserted": 4,
        "filtered": 3,
        "classified": 2,
        "errors": 1,
        "error_message": "boom",
    }
