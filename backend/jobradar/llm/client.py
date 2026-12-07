import logging
import os

import httpx
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)


MAX_ATTEMPTS = 3  # initial call + 2 retries


class OllamaUnavailableError(Exception):
    """Ollama cannot be reached."""


class LLMOutputError(Exception):
    """No valid output after all retries."""


def ollama_model() -> str:
    return os.environ.get("OLLAMA_MODEL", "qwen2.5:14b")


def make_ollama_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=os.environ.get("OLLAMA_URL", "http://localhost:11434"), timeout=120.0
    )


async def chat_json[T: BaseModel](
    client: httpx.AsyncClient, *, model: str, system: str, user: str, schema: type[T]
) -> T:
    body = {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "format": schema.model_json_schema(),
        "options": {"temperature": 0, "num_ctx": 8192},
    }
    last_error: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = await client.post("/api/chat", json=body)
            resp.raise_for_status()
            return schema.model_validate_json(resp.json()["message"]["content"])
        except httpx.ConnectError as exc:
            raise OllamaUnavailableError(f"cannot reach Ollama: {exc}") from exc
        except (
            ValidationError,
            httpx.HTTPStatusError,
            httpx.TimeoutException,
            KeyError,
            TypeError,
            ValueError,  # resp.json() on a non-JSON body
        ) as exc:
            last_error = exc
            logger.warning("LLM attempt %d/%d failed: %s", attempt, MAX_ATTEMPTS, exc)
    raise LLMOutputError(f"no valid output after {MAX_ATTEMPTS} attempts: {last_error}")
