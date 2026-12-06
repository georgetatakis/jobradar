import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.config import (
    DEFAULT_PROFILES_PATH,
    CompanyConfig,
    load_companies,
    load_search_profiles,
)
from jobradar.db.models import AtsType, RunStatus, Source
from jobradar.db.session import make_sessionmaker
from jobradar.pipeline.normalize import normalize_company_name
from jobradar.pipeline.run import run_source

FIXTURE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "greenhouse_jobs.json").read_text(encoding="utf-8")
)

PROFILES = load_search_profiles(DEFAULT_PROFILES_PATH)


def cfg(slug: str, active: bool = True) -> CompanyConfig:
    return CompanyConfig(
        name=slug.title(), ats_type=AtsType.GREENHOUSE, ats_slug=slug, active=active
    )


def transport(seen: list[str], ok: set[str], crash: str | None = None) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        slug = request.url.path.split("/")[-2]
        seen.append(slug)
        if slug == crash:
            raise RuntimeError("boom")
        return httpx.Response(200, json=FIXTURE) if slug in ok else httpx.Response(404)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def count(session: AsyncSession, sql: str) -> int:
    return int((await session.execute(text(sql))).scalar_one())


async def test_partial_run_then_idempotent_rerun(session: AsyncSession) -> None:
    maker = make_sessionmaker()
    companies = [cfg("alpha"), cfg("beta")]
    async with transport([], {"alpha"}) as client:
        first = await run_source(
            Source.GREENHOUSE,
            sessionmaker=maker,
            client=client,
            companies=companies,
            profiles=PROFILES,
        )
        second = await run_source(
            Source.GREENHOUSE,
            sessionmaker=maker,
            client=client,
            companies=companies,
            profiles=PROFILES,
        )
    await maker.kw["bind"].dispose()

    assert first.status == RunStatus.PARTIAL
    assert (first.fetched, first.inserted, first.errors) == (3, 3, 1)
    # all 3 fixture postings fail the default profile; the rerun has nothing pending
    assert (first.filtered, second.filtered) == (3, 0)
    assert await count(session, "SELECT COALESCE(SUM(filtered), 0) FROM pipeline_runs") == 3
    assert first.error_message is not None and "beta" in first.error_message
    assert (second.inserted, second.fetched) == (0, 3)
    assert await count(session, "SELECT COUNT(*) FROM companies") == 2
    assert await count(session, "SELECT COUNT(*) FROM raw_postings") == 3
    assert await count(session, "SELECT COUNT(*) FROM pipeline_runs") == 2
    assert (
        await count(
            session,
            "SELECT COUNT(*) FROM pipeline_runs WHERE finished_at IS NOT NULL AND status='partial'",
        )
        == 2
    )


async def test_all_companies_failing_is_failed(session: AsyncSession) -> None:
    maker = make_sessionmaker()
    async with transport([], set()) as client:
        summary = await run_source(
            Source.GREENHOUSE,
            sessionmaker=maker,
            client=client,
            companies=[cfg("alpha"), cfg("beta")],
            profiles=PROFILES,
        )
    await maker.kw["bind"].dispose()
    assert summary.status == RunStatus.FAILED


async def test_inactive_company_synced_not_fetched(session: AsyncSession) -> None:
    maker = make_sessionmaker()
    seen: list[str] = []
    async with transport(seen, {"alpha"}) as client:
        summary = await run_source(
            Source.GREENHOUSE,
            sessionmaker=maker,
            client=client,
            companies=[cfg("alpha"), cfg("gamma", active=False)],
            profiles=PROFILES,
        )
    await maker.kw["bind"].dispose()
    assert summary.status == RunStatus.SUCCESS
    assert set(seen) == {"alpha"}
    assert await count(session, "SELECT COUNT(*) FROM companies WHERE active = 0") == 1


async def test_crash_marks_run_failed_and_keeps_earlier_companies(session: AsyncSession) -> None:
    maker = make_sessionmaker()
    async with transport([], {"alpha"}, crash="beta") as client:
        with pytest.raises(RuntimeError, match="boom"):
            await run_source(
                Source.GREENHOUSE,
                sessionmaker=maker,
                client=client,
                companies=[cfg("alpha"), cfg("beta")],
                profiles=PROFILES,
            )
    await maker.kw["bind"].dispose()
    assert await count(session, "SELECT COUNT(*) FROM raw_postings") == 3
    row = (
        await session.execute(
            text("SELECT status, finished_at, error_message, fetched FROM pipeline_runs")
        )
    ).one()
    assert row.status == "failed"
    assert row.finished_at is not None
    assert row.error_message.startswith("RuntimeError: boom")
    assert row.fetched == 3


def test_normalize_company_name() -> None:
    assert normalize_company_name("Stripe, Inc.") == "stripe"
    assert normalize_company_name("  Acme   Corp ") == "acme"
    assert normalize_company_name("Datadog") == "datadog"


def test_load_companies(tmp_path: Path) -> None:
    good = tmp_path / "c.yaml"
    good.write_text("companies:\n  - {name: A, ats_type: greenhouse, ats_slug: a}\n")
    assert load_companies(good)[0].active is True
    bad = tmp_path / "bad.yaml"
    bad.write_text("companies:\n  - {name: A, ats_type: greenhouse}\n")
    with pytest.raises(ValueError, match="bad.yaml"):
        load_companies(bad)
    with pytest.raises(ValueError, match="missing.yaml"):
        load_companies(tmp_path / "missing.yaml")
