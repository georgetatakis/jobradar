import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from jobradar.collectors.ashby import AshbyCollector
from jobradar.collectors.base import CollectorError, CompanyRef
from jobradar.collectors.http import USER_AGENT
from jobradar.db.models import Source

FIXTURE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "ashby_jobs.json").read_text(encoding="utf-8")
)
COMPANY = CompanyRef(name="Linear", ats_slug="linear")


def client_for(response: httpx.Response) -> tuple[httpx.AsyncClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return response

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), headers={"User-Agent": USER_AGENT}
    )
    return client, seen


async def test_collects_fixture() -> None:
    client, seen = client_for(httpx.Response(200, json=FIXTURE))
    result = await AshbyCollector(client).collect(COMPANY)

    assert len(result.postings) == 3
    assert [p.source_job_id for p in result.postings] == [j["id"] for j in FIXTURE["jobs"]]
    assert all(p.source == Source.ASHBY for p in result.postings)
    assert [p.payload for p in result.postings] == FIXTURE["jobs"]
    assert result.errors == 0
    assert seen[0].headers["User-Agent"] == USER_AGENT
    assert seen[0].url.path == "/posting-api/job-board/linear"
    assert seen[0].url.params["includeCompensation"] == "true"


async def test_invalid_job_is_skipped() -> None:
    data = copy.deepcopy(FIXTURE)
    del data["jobs"][1]["jobUrl"]
    client, _ = client_for(httpx.Response(200, json=data))
    result = await AshbyCollector(client).collect(COMPANY)

    assert len(result.postings) == 2
    assert result.errors == 1


async def test_unlisted_job_is_skipped_without_error() -> None:
    data = copy.deepcopy(FIXTURE)
    data["jobs"][0]["isListed"] = False
    client, _ = client_for(httpx.Response(200, json=data))
    result = await AshbyCollector(client).collect(COMPANY)

    assert len(result.postings) == 2
    assert result.errors == 0


async def test_response_without_jobs_list_raises() -> None:
    client, _ = client_for(httpx.Response(200, json={"jobs": "nope"}))
    with pytest.raises(CollectorError):
        await AshbyCollector(client).collect(COMPANY)


async def test_404_raises() -> None:
    client, _ = client_for(httpx.Response(404))
    with pytest.raises(CollectorError):
        await AshbyCollector(client).collect(COMPANY)
