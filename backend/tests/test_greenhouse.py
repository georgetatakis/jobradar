import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from jobradar.collectors.base import CollectorError, CompanyRef
from jobradar.collectors.greenhouse import GreenhouseCollector
from jobradar.collectors.http import USER_AGENT, get_json
from jobradar.db.models import Source

FIXTURE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "greenhouse_jobs.json").read_text(encoding="utf-8")
)
COMPANY = CompanyRef(name="Twilio", ats_slug="twilio")


class Sleeper:
    def __init__(self) -> None:
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


def client_for(*responses: httpx.Response) -> tuple[httpx.AsyncClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return queue.pop(0) if len(queue) > 1 else queue[0]

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), headers={"User-Agent": USER_AGENT}
    )
    return client, seen


async def test_collects_fixture() -> None:
    client, seen = client_for(httpx.Response(200, json=FIXTURE))
    result = await GreenhouseCollector(client).collect(COMPANY)

    assert [p.source_job_id for p in result.postings] == [str(j["id"]) for j in FIXTURE["jobs"]]
    assert all(p.source == Source.GREENHOUSE for p in result.postings)
    assert [p.payload for p in result.postings] == FIXTURE["jobs"]
    assert result.errors == 0
    assert seen[0].headers["User-Agent"] == USER_AGENT
    assert seen[0].url.params["content"] == "true"
    assert seen[0].url.path == "/v1/boards/twilio/jobs"


async def test_invalid_job_is_skipped() -> None:
    data = copy.deepcopy(FIXTURE)
    del data["jobs"][1]["id"]
    client, _ = client_for(httpx.Response(200, json=data))
    result = await GreenhouseCollector(client).collect(COMPANY)

    assert len(result.postings) == 2
    assert result.errors == 1


async def test_429_retry_after_then_success() -> None:
    client, _ = client_for(
        httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, json=FIXTURE)
    )
    sleep = Sleeper()
    data = await get_json(client, "https://x.test/jobs", sleep=sleep)

    assert data == FIXTURE
    assert sleep.calls == [7]


async def test_429_forever_raises_after_max_retries() -> None:
    client, seen = client_for(httpx.Response(429))
    sleep = Sleeper()
    with pytest.raises(CollectorError):
        await get_json(client, "https://x.test/jobs", max_retries=3, sleep=sleep)

    assert sleep.calls == [1, 2, 4]
    assert len(seen) == 4


async def test_5xx_retried_and_404_not() -> None:
    client, _ = client_for(httpx.Response(503), httpx.Response(200, json=FIXTURE))
    sleep = Sleeper()
    assert await get_json(client, "https://x.test/jobs", sleep=sleep) == FIXTURE
    assert len(sleep.calls) == 1

    client, seen = client_for(httpx.Response(404))
    sleep = Sleeper()
    with pytest.raises(CollectorError):
        await get_json(client, "https://x.test/jobs", sleep=sleep)
    assert sleep.calls == []
    assert len(seen) == 1


async def test_response_without_jobs_list_raises() -> None:
    client, _ = client_for(httpx.Response(200, json={"jobs": "nope"}))
    with pytest.raises(CollectorError):
        await GreenhouseCollector(client).collect(COMPANY)
