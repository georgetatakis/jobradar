from pydantic import BaseModel, ConfigDict, Field


class Classification(BaseModel):
    model_config = ConfigDict(extra="ignore")

    fit_score: int = Field(ge=0, le=100)
    fit_reason: str = Field(min_length=1)
