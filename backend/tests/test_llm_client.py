import json

import httpx
import pytest

from jobradar.llm.client import LLMOutputError, OllamaUnavailableError, chat_json
from jobradar.llm.schemas import Classification

VALID = {
    "seniority": "entry",
    "workplace_type": "remote",
    "tags": ["python"],
    "fit_score": 80,
    "fit_reason": "Entry-level Python role.",
}


def _client(
    responses: list[httpx.Response | Exception], calls: list[httpx.Request]
) -> httpx.AsyncClient:
    it = iter(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        r = next(it)
        if isinstance(r, Exception):
            raise r
        return r

    return httpx.AsyncClient(base_url="http://ollama", transport=httpx.MockTransport(handler))


def _ok(content: str) -> httpx.Response:
    return httpx.Response(200, json={"message": {"content": content}})


async def _run(client: httpx.AsyncClient) -> Classification:
    return await chat_json(client, model="m", system="s", user="u", schema=Classification)


async def test_valid_first_try() -> None:
    calls: list[httpx.Request] = []
    result = await _run(_client([_ok(json.dumps(VALID))], calls))
    assert result.fit_score == 80
    assert len(calls) == 1


async def test_retry_after_invalid_json() -> None:
    calls: list[httpx.Request] = []
    result = await _run(_client([_ok("not json"), _ok(json.dumps(VALID))], calls))
    assert result.seniority == "entry"
    assert len(calls) == 2


async def test_three_failures_raise() -> None:
    calls: list[httpx.Request] = []
    with pytest.raises(LLMOutputError):
        await _run(_client([_ok("{}")] * 3, calls))
    assert len(calls) == 3


async def test_connect_error_is_unavailable() -> None:
    calls: list[httpx.Request] = []
    with pytest.raises(OllamaUnavailableError):
        await _run(_client([httpx.ConnectError("refused")], calls))
    assert len(calls) == 1


async def test_request_body() -> None:
    calls: list[httpx.Request] = []
    await _run(_client([_ok(json.dumps(VALID))], calls))
    body = json.loads(calls[0].content)
    assert body["format"] == Classification.model_json_schema()
    assert body["options"] == {"temperature": 0, "num_ctx": 8192}
    assert body["stream"] is False
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
