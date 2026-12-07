from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from jobradar.db.models import Seniority, WorkplaceType


class Classification(BaseModel):
    model_config = ConfigDict(extra="ignore")

    seniority: Seniority
    workplace_type: WorkplaceType
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    salary_period: Literal["year", "month", "hour"] | None = None
    salary_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    tags: list[str]
    fit_score: int = Field(ge=0, le=100)
    fit_reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def _salary_order(self) -> Self:
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_min > self.salary_max
        ):
            raise ValueError("salary_min is greater than salary_max")
        return self
