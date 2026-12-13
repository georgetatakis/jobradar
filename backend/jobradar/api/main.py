from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from jobradar.api import applications, jobs, pipeline, profiles
from jobradar.db.session import make_sessionmaker


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.sessionmaker = make_sessionmaker()
    try:
        yield
    finally:
        await app.state.sessionmaker.kw["bind"].dispose()


app = FastAPI(title="JobRadar", lifespan=lifespan)
app.include_router(pipeline.router)
app.include_router(jobs.router)
app.include_router(applications.router)
app.include_router(profiles.router)


class HealthResponse(BaseModel):
    status: Literal["ok"]


@app.get("/health")
async def health() -> HealthResponse:
    return HealthResponse(status="ok")
