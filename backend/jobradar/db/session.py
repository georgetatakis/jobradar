import os
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


def make_sessionmaker(url: str | None = None) -> async_sessionmaker[AsyncSession]:
    url = url or os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set; e.g. mysql+aiomysql://user:pass@localhost:3306/jobradar"
        )
    engine = create_async_engine(url, pool_pre_ping=True)
    return async_sessionmaker(engine, expire_on_commit=False)


def utcnow() -> datetime:
    # columns are DATETIME(6) without tz; we store naive UTC
    return datetime.now(UTC).replace(tzinfo=None)


# DB stores naive UTC; this labels it UTC so JSON carries the offset.
UtcDatetime = Annotated[datetime, AfterValidator(lambda d: d.replace(tzinfo=UTC))]
