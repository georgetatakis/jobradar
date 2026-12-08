from pydantic import BaseModel, ConfigDict

from jobradar.db.models import JobStatus


class JobStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: JobStatus
