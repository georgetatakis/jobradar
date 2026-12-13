import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession
from testcontainers.community.mysql import MySqlContainer

from jobradar.api.deps import get_session
from jobradar.api.main import app
from jobradar.db.session import make_sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def mysql_container() -> Iterator[MySqlContainer]:
    # Override DATABASE_URL (tasks.ps1 preloads the dev DB) so tests never touch dev data.
    old = os.environ.get("DATABASE_URL")
    with MySqlContainer("mysql:8.4", dialect="pymysql") as mysql:
        url = mysql.get_connection_url()
        assert url.startswith("mysql+pymysql://"), url
        os.environ["DATABASE_URL"] = url.replace("mysql+pymysql://", "mysql+aiomysql://")
        try:
            yield mysql
        finally:
            if old is None:
                os.environ.pop("DATABASE_URL", None)
            else:
                os.environ["DATABASE_URL"] = old


@pytest.fixture(scope="session")
def sync_engine(mysql_container: MySqlContainer) -> Iterator[Engine]:
    engine = create_engine(mysql_container.get_connection_url())
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def db_at_head(mysql_container: MySqlContainer) -> None:
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")


@pytest.fixture
async def session(db_at_head: None) -> AsyncIterator[AsyncSession]:
    maker = make_sessionmaker()
    async with maker() as s:
        yield s
        await s.rollback()
        await s.execute(text("UPDATE raw_postings SET job_id = NULL"))
        for t in (
            "application_events",
            "applications",
            "jobs",
            "raw_postings",
            "companies",
            "pipeline_runs",
        ):
            await s.execute(text(f"DELETE FROM {t}"))
        await s.commit()
    await maker.kw["bind"].dispose()


@pytest.fixture
async def api_client(session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    async def _override() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = _override
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.clear()
