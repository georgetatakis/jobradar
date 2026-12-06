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

BOARD_URL = "https://api.ashbyhq.com/posting-api/job-board/{slug}"


class AshbyJob(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    title: str
    jobUrl: str
    publishedAt: str


class AshbyCollector(BaseCollector):
    source: ClassVar[Source] = Source.ASHBY

    async def collect(self, company: CompanyRef) -> CollectionResult:
        url = BOARD_URL.format(slug=company.ats_slug)
        data = await get_json(self.client, url, params={"includeCompensation": "true"})
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise CollectorError(f"unexpected response shape from {url}")
        result = CollectionResult()
        for item in data["jobs"]:
            if isinstance(item, dict) and item.get("isListed") is False:
                logger.debug("skipping unlisted job %s for %s", item.get("id"), company.ats_slug)
                continue
            try:
                job = AshbyJob.model_validate(item)
            except ValidationError as exc:
                logger.warning("skipping invalid job for %s: %s", company.ats_slug, exc)
                result.errors += 1
                continue
            result.postings.append(
                CollectedPosting(source=self.source, source_job_id=job.id, payload=item)
            )
        return result
