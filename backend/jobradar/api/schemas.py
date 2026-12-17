from datetime import date
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from jobradar.db.models import ApplicationStatus, JobStatus
from jobradar.db.repositories import ApplicationOut, RankedJob


class JobPage(BaseModel):
    items: list[RankedJob]
    limit: int
    offset: int


class JobStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: JobStatus

    @model_validator(mode="after")
    def _not_applied(self) -> Self:
        if self.status == JobStatus.APPLIED:
            raise ValueError("applied is set by creating an application")
        return self


def _http_url(v: str) -> str:
    # The url is rendered as a link, so only plain web schemes are allowed.
    if not v.lower().startswith(("http://", "https://")):
        raise ValueError("url must start with http:// or https://")
    return v


Url = Annotated[str, Field(max_length=2048), AfterValidator(_http_url)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
Name = Annotated[str, Field(max_length=200)]
NextStep = Annotated[str, Field(max_length=300)]


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: int | None = None
    company: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
        | None
    ) = None
    title: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
        | None
    ) = None
    url: Url | None = None
    location: Annotated[str, Field(max_length=300)] | None = None
    status: ApplicationStatus = ApplicationStatus.APPLIED
    applied_on: date | None = None
    salary_asked: Annotated[int, Field(ge=0)] | None = None
    salary_currency: Currency | None = None
    cover_letter: str | None = None
    contact_name: Name | None = None
    notes: str | None = None
    next_step: NextStep | None = None
    next_step_date: date | None = None

    @model_validator(mode="after")
    def _one_source(self) -> Self:
        if self.job_id is not None:
            if any(v is not None for v in (self.company, self.title, self.url, self.location)):
                raise ValueError("company, title, url and location come from the job")
        elif self.company is None or self.title is None:
            raise ValueError("company and title are required without job_id")
        return self


class ApplicationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
        | None
    ) = None
    title: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
        | None
    ) = None
    url: Url | None = None
    location: Annotated[str, Field(max_length=300)] | None = None
    status: ApplicationStatus | None = None
    notes: str | None = None
    contact_name: Name | None = None
    salary_asked: Annotated[int, Field(ge=0)] | None = None
    salary_currency: Currency | None = None
    cover_letter: str | None = None
    applied_on: date | None = None
    next_step: NextStep | None = None
    next_step_date: date | None = None

    @model_validator(mode="after")
    def _not_null(self) -> Self:
        for f in ("status", "applied_on", "company", "title"):
            if f in self.model_fields_set and getattr(self, f) is None:
                raise ValueError(f"{f} cannot be null")
        return self


class ApplicationPage(BaseModel):
    items: list[ApplicationOut]
    limit: int
    offset: int
