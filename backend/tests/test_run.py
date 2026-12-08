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
from jobradar.pipeline.run import RunSummary, run, run_source

FIXTURE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "greenhouse_jobs.json").read_text(encoding="utf-8")
)

PROFILES = load_search_profiles(DEFAULT_PROFILES_PATH)
# all fixture postings are filtered before classification, so this never gets called
LLM = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(500)))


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
            llm=LLM,
            model="m",
        )
        second = await run_source(
            Source.GREENHOUSE,
            sessionmaker=maker,
            client=client,
            companies=companies,
            profiles=PROFILES,
            llm=LLM,
            model="m",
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
            llm=LLM,
            model="m",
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
            llm=LLM,
            model="m",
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
                llm=LLM,
                model="m",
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


ONE_JOB = {
    "jobs": [
        {
            "id": 1,
            "title": "Backend Engineer",
            "absolute_url": "https://example.com/jobs/1",
            "updated_at": "2026-12-01T00:00:00Z",
            "first_published": "2026-12-01T00:00:00Z",
            "location": {"name": "New York, NY"},
            "content": "&lt;p&gt;Build Python APIs. 1+ years of experience.&lt;/p&gt;",
        }
    ]
}


def _patch_run_clients(monkeypatch: pytest.MonkeyPatch, ollama: httpx.Response | Exception) -> None:
    def greenhouse(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=ONE_JOB)

    def chat(request: httpx.Request) -> httpx.Response:
        if isinstance(ollama, Exception):
            raise ollama
        return ollama

    monkeypatch.setattr(
        "jobradar.pipeline.run.make_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(greenhouse)),
    )
    monkeypatch.setattr(
        "jobradar.pipeline.run.make_ollama_client",
        lambda: httpx.AsyncClient(base_url="http://ollama", transport=httpx.MockTransport(chat)),
    )


async def _run_one_job(tmp_path: Path) -> list[RunSummary]:
    companies = tmp_path / "companies.yaml"
    companies.write_text("companies:\n  - {name: Alpha, ats_type: greenhouse, ats_slug: alpha}\n")
    return await run("greenhouse", companies)


async def test_run_classifies_new_job(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reply = {"fit_score": 77, "fit_reason": "Python backend."}
    _patch_run_clients(
        monkeypatch, httpx.Response(200, json={"message": {"content": json.dumps(reply)}})
    )
    summaries = await _run_one_job(tmp_path)
    assert [(s.status, s.inserted, s.classified) for s in summaries] == [(RunStatus.SUCCESS, 1, 1)]
    row = (await session.execute(text("SELECT classification_status, fit_score FROM jobs"))).one()
    assert (row.classification_status, row.fit_score) == ("classified", 77)
    assert await count(session, "SELECT classified FROM pipeline_runs") == 1


async def test_run_survives_ollama_down(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_run_clients(monkeypatch, httpx.ConnectError("down"))
    summaries = await _run_one_job(tmp_path)
    assert [(s.status, s.errors, s.classified) for s in summaries] == [(RunStatus.PARTIAL, 1, 0)]
    assert summaries[0].error_message is not None and "ollama" in summaries[0].error_message
    row = (await session.execute(text("SELECT classification_status, fit_score FROM jobs"))).one()
    assert (row.classification_status, row.fit_score) == ("pending", None)


async def test_run_counts_unclassified_as_errors(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_run_clients(monkeypatch, httpx.Response(200, json={"message": {"content": "not json"}}))
    summaries = await _run_one_job(tmp_path)
    assert [(s.status, s.errors, s.classified) for s in summaries] == [(RunStatus.PARTIAL, 1, 0)]
    assert (
        await count(
            session, "SELECT COUNT(*) FROM jobs WHERE classification_status = 'unclassified'"
        )
        == 1
    )
