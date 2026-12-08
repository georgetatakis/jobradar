from pydantic import BaseModel, ConfigDict

from jobradar.db.models import JobStatus
from jobradar.db.repositories import RankedJob


class JobPage(BaseModel):
    items: list[RankedJob]
    limit: int
    offset: int


class JobStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: JobStatus
