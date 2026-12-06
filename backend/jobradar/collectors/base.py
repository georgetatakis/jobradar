from abc import ABC, abstractmethod
from typing import Any, ClassVar

import httpx
from pydantic import BaseModel, ConfigDict, Field

from jobradar.db.models import Source


class CompanyRef(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    ats_slug: str


class CollectedPosting(BaseModel):
    source: Source
    source_job_id: str
    payload: dict[str, Any]  # untouched API item, so the pipeline can re-run without re-fetching


class CollectionResult(BaseModel):
    postings: list[CollectedPosting] = Field(default_factory=list)
    errors: int = 0  # items skipped because they failed validation


class CollectorError(Exception):
    """A whole company failed (404 board, retries exhausted, bad response shape)."""


class BaseCollector(ABC):
    source: ClassVar[Source]

    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    @abstractmethod
    async def collect(self, company: CompanyRef) -> CollectionResult: ...
