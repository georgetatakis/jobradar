import logging
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, ValidationError

from jobradar.collectors.base import (
    BaseCollector,
    CollectedPosting,
    CollectionResult,
    CollectorError,
    CompanyRef,
)
from jobradar.collectors.http import get_json
from jobradar.db.models import Source

logger = logging.getLogger(__name__)

POSTINGS_URL = "https://api.lever.co/v0/postings/{slug}"


class LeverPosting(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    text: str
    hostedUrl: str  # Lever field names
    createdAt: int


class LeverCollector(BaseCollector):
    source: ClassVar[Source] = Source.LEVER

    async def collect(self, company: CompanyRef) -> CollectionResult:
        url = POSTINGS_URL.format(slug=company.ats_slug)
        # No pagination: one unpaginated call returned all 302 postings of a large board.
        data = await get_json(self.client, url, params={"mode": "json"})
        if not isinstance(data, list):
            raise CollectorError(f"unexpected response shape from {url}")
        result = CollectionResult()
        for item in data:
            try:
                posting = LeverPosting.model_validate(item)
            except ValidationError as exc:
                logger.warning("skipping invalid posting for %s: %s", company.ats_slug, exc)
                result.errors += 1
                continue
            result.postings.append(
                CollectedPosting(source=self.source, source_job_id=posting.id, payload=item)
            )
        return result
