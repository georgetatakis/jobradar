import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from jobradar.collectors.base import CollectorError

logger = logging.getLogger(__name__)

USER_AGENT = "JobRadar/0.1 (personal job search; +https://github.com/georgetatakis/jobradar)"
_MAX_WAIT = 60.0


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT}, timeout=30.0, follow_redirects=True
    )


def _wait_seconds(response: httpx.Response | None, attempt: int) -> float:
    retry_after = response.headers.get("Retry-After", "") if response is not None else ""
    wait = float(retry_after) if retry_after.isdigit() else 2.0**attempt
    return min(wait, _MAX_WAIT)


async def get_json(
    client: httpx.AsyncClient,
    url: str,
    *,
    params: dict[str, str] | None = None,
    max_retries: int = 3,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> Any:
    for attempt in range(max_retries + 1):
        response: httpx.Response | None = None
        try:
            response = await client.get(url, params=params)
            code = response.status_code
            if code != 429 and code < 500:
                if code >= 400:
                    raise CollectorError(f"GET {url} failed with HTTP {code}")
                return response.json()
            status = str(code)
        except httpx.TransportError as exc:
            status = type(exc).__name__
            response = None
        except ValueError as exc:
            raise CollectorError(f"GET {url} returned invalid JSON") from exc
        if attempt == max_retries:
            raise CollectorError(f"GET {url} failed after {max_retries} retries (last: {status})")
        wait = _wait_seconds(response, attempt)
        logger.warning("retrying %s (status=%s, wait=%.1fs)", url, status, wait)
        await sleep(wait)
    raise AssertionError("unreachable")
