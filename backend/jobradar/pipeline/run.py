import logging
from pathlib import Path

import httpx
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from jobradar.collectors.ashby import AshbyCollector
from jobradar.collectors.base import BaseCollector, CollectorError, CompanyRef
from jobradar.collectors.greenhouse import GreenhouseCollector
from jobradar.collectors.http import make_client
from jobradar.collectors.lever import LeverCollector
from jobradar.config import (
    DEFAULT_PROFILES_PATH,
    CompanyConfig,
    SearchProfileConfig,
    load_companies,
    load_search_profiles,
)
from jobradar.db.models import RunStatus, Source
from jobradar.db.repositories import (
    CompanyRepository,
    PipelineRunRepository,
    RawPostingRepository,
    SearchProfileRepository,
)
from jobradar.db.session import make_sessionmaker
from jobradar.llm.client import make_ollama_client, ollama_model
from jobradar.pipeline.classify import classify_pending
from jobradar.pipeline.normalize import normalize_company_name
from jobradar.pipeline.process import process_pending

logger = logging.getLogger(__name__)

COLLECTORS: dict[Source, type[BaseCollector]] = {
    Source.GREENHOUSE: GreenhouseCollector,
    Source.ASHBY: AshbyCollector,
    Source.LEVER: LeverCollector,
}


class RunSummary(BaseModel):
    source: Source
    run_id: int
    status: RunStatus
    fetched: int
    inserted: int
    filtered: int
    classified: int
    errors: int
    error_message: str | None


async def run_source(
    source: Source,
    *,
    sessionmaker: async_sessionmaker[AsyncSession],
    client: httpx.AsyncClient,
    companies: list[CompanyConfig],
    profiles: list[SearchProfileConfig],
    llm: httpx.AsyncClient,
    model: str,
) -> RunSummary:
    matching = [c for c in companies if c.ats_type.value == source.value]
    collector = COLLECTORS[source](client)
    fetched = inserted = errors = failed_companies = filtered = classified = 0
    error_message: str | None = None
    active = [c for c in matching if c.active]

    company_ids: dict[str, int] = {}
    async with sessionmaker() as session:
        for c in matching:
            company_ids[c.ats_slug] = await CompanyRepository(session).upsert(
                c.name, normalize_company_name(c.name), c.ats_type, c.ats_slug, c.active
            )
        for profile in profiles:
            await SearchProfileRepository(session).upsert(profile)
        await session.commit()
        run_id = await PipelineRunRepository(session).start(source)
        await session.commit()

        try:
            raw = RawPostingRepository(session)
            for c in active:
                try:
                    result = await collector.collect(CompanyRef(name=c.name, ats_slug=c.ats_slug))
                except CollectorError as exc:
                    logger.error("collector failed for %s: %s", c.ats_slug, exc)
                    errors += 1
                    failed_companies += 1
                    error_message = f"{c.ats_slug}: {exc}"
                    continue
                for p in result.postings:
                    fetched += 1
                    if await raw.upsert(
                        p.source, p.source_job_id, p.payload, company_id=company_ids[c.ats_slug]
                    ):
                        inserted += 1
                errors += result.errors
                await session.commit()
            counts = await process_pending(session, source, profiles)
            filtered = counts.filtered
            errors += counts.errors
            classify = await classify_pending(session, llm, model)
            classified = classify.classified
            errors += classify.unclassified
            if classify.stopped:
                errors += 1
                msg = "ollama unavailable; jobs left pending"
                error_message = f"{error_message}; {msg}" if error_message else msg
        except Exception as exc:  # the one place a run must record its own failure, then re-raise
            logger.exception("run %d for %s crashed", run_id, source)
            await session.rollback()
            await PipelineRunRepository(session).finish(
                run_id,
                RunStatus.FAILED,
                fetched=fetched,
                inserted=inserted,
                filtered=filtered,
                classified=classified,
                errors=errors,
                error_message=f"{type(exc).__name__}: {exc}",
            )
            await session.commit()
            raise

        if errors == 0:
            status = RunStatus.SUCCESS
        elif active and failed_companies == len(active):
            status = RunStatus.FAILED
        else:
            status = RunStatus.PARTIAL
        await PipelineRunRepository(session).finish(
            run_id,
            status,
            fetched=fetched,
            inserted=inserted,
            filtered=filtered,
            classified=classified,
            errors=errors,
            error_message=error_message,
        )
        await session.commit()

    return RunSummary(
        source=source,
        run_id=run_id,
        status=status,
        fetched=fetched,
        inserted=inserted,
        filtered=filtered,
        classified=classified,
        errors=errors,
        error_message=error_message,
    )


async def run(
    source: str,
    companies_path: Path,
    profiles_path: Path = DEFAULT_PROFILES_PATH,
) -> list[RunSummary]:
    sources = list(COLLECTORS) if source == "all" else [Source(source)]
    companies = load_companies(companies_path)
    profiles = load_search_profiles(profiles_path)
    sessionmaker = make_sessionmaker()
    try:
        async with make_client() as client, make_ollama_client() as llm:
            return [
                await run_source(
                    s,
                    sessionmaker=sessionmaker,
                    client=client,
                    companies=companies,
                    profiles=profiles,
                    llm=llm,
                    model=ollama_model(),
                )
                for s in sources
            ]
    finally:
        await sessionmaker.kw["bind"].dispose()
