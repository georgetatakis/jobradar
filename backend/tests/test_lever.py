import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from jobradar.collectors.base import CollectorError, CompanyRef
from jobradar.collectors.http import USER_AGENT
from jobradar.collectors.lever import LeverCollector
from jobradar.db.models import Source

FIXTURE: list[dict[str, Any]] = json.loads(
    (Path(__file__).parent / "fixtures" / "lever_postings.json").read_text(encoding="utf-8")
)
COMPANY = CompanyRef(name="Zopa", ats_slug="zopa")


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
    result = await LeverCollector(client).collect(COMPANY)

    assert [p.source_job_id for p in result.postings] == [p["id"] for p in FIXTURE]
    assert len(result.postings) == 3
    assert all(p.source == Source.LEVER for p in result.postings)
    assert [p.payload for p in result.postings] == FIXTURE
    assert result.errors == 0
    assert seen[0].headers["User-Agent"] == USER_AGENT
    assert seen[0].url.params["mode"] == "json"
    assert seen[0].url.path == "/v0/postings/zopa"


async def test_invalid_posting_is_skipped() -> None:
    data = copy.deepcopy(FIXTURE)
    del data[1]["id"]
    client, _ = client_for(httpx.Response(200, json=data))
    result = await LeverCollector(client).collect(COMPANY)

    assert len(result.postings) == 2
    assert result.errors == 1


async def test_non_list_response_raises() -> None:
    client, _ = client_for(httpx.Response(200, json={"ok": False}))
    with pytest.raises(CollectorError):
        await LeverCollector(client).collect(COMPANY)


async def test_404_raises() -> None:
    client, _ = client_for(httpx.Response(404, json={"ok": False}))
    with pytest.raises(CollectorError):
        await LeverCollector(client).collect(COMPANY)
