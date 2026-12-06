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

BOARD_URL = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"


class GreenhouseJob(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    title: str
    absolute_url: str
    updated_at: str


class GreenhouseCollector(BaseCollector):
    source: ClassVar[Source] = Source.GREENHOUSE

    async def collect(self, company: CompanyRef) -> CollectionResult:
        url = BOARD_URL.format(slug=company.ats_slug)
        data = await get_json(self.client, url, params={"content": "true"})
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise CollectorError(f"unexpected response shape from {url}")
        result = CollectionResult()
        for item in data["jobs"]:
            try:
                job = GreenhouseJob.model_validate(item)
            except ValidationError as exc:
                logger.warning("skipping invalid job for %s: %s", company.ats_slug, exc)
                result.errors += 1
                continue
            result.postings.append(
                CollectedPosting(source=self.source, source_job_id=str(job.id), payload=item)
            )
        return result
