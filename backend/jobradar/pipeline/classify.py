import hashlib
import logging
import re
from datetime import datetime
from pathlib import Path

import httpx
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from jobradar.db.models import ClassificationStatus, Job, Seniority, WorkplaceType
from jobradar.db.session import utcnow
from jobradar.llm.client import LLMOutputError, OllamaUnavailableError, chat_json
from jobradar.llm.schemas import Classification
from jobradar.pipeline.location import LocationClass, classify_location
from jobradar.pipeline.prefilter import max_years
from jobradar.pipeline.salary import parse_salary
from jobradar.pipeline.tech_tags import match_tags
from jobradar.pipeline.workplace import detect_workplace

logger = logging.getLogger(__name__)

_ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = _ROOT / "jobradar" / "llm" / "prompts"
PROMPT_NAME = "classify_v5"
PROFILE_PATH = _ROOT.parent / "config" / "target_profile.md"

_PROFILE = PROFILE_PATH.read_text(encoding="utf-8")


def load_prompt(name: str) -> tuple[str, str]:
    """Return (system prompt with the profile filled in, prompt version) for a prompt file."""
    text = (PROMPTS_DIR / f"{name}.txt").read_text(encoding="utf-8")
    version = f"{name}-" + hashlib.sha256(_PROFILE.encode("utf-8")).hexdigest()[:8]
    return text.replace("{profile}", _PROFILE), version


SYSTEM_PROMPT, PROMPT_VERSION = load_prompt(PROMPT_NAME)

# shortcut: 12_000 chars is roughly 3k tokens, which fits num_ctx 8192 with the prompt;
# upgrade when num_ctx grows or long postings lose needed detail (chunk or summarize).
_MAX_DESCRIPTION_CHARS = 12_000


_LOCATION_LABEL: dict[LocationClass, str] = {
    "us": "US",
    "other": "outside the US",
    "unclear": "unclear",
}

_SENIOR_TITLE = re.compile(r"\b(?:senior|sr\.?|staff|principal|lead)\b", re.IGNORECASE)


def _location_class(job: Job) -> LocationClass:
    return classify_location([job.location] if job.location else [], None)


_INTERN_TITLE = re.compile(r"\bintern(?:ship)?\b", re.IGNORECASE)
_ENTRY_WORDS = re.compile(
    r"\b(?:new grad(?:uate)?s?|junior|entry[ -]level|early career)\b", re.IGNORECASE
)


# shortcut: a few phrases; "graduating in 2027" is left out on purpose (that is a student, not a
# grad). Upgrade if eligible internships still get capped.
_GRAD_ELIGIBLE = re.compile(
    r"\b(?:recent|new) grad(?:uate)?s?\b"
    r"|\bgraduated\b[^.]{0,60}\b(?:last|past) (?:year|12 months)\b"
    r"|\bgraduated in (?:20\d\d|dec(?:ember)?|spring|summer)\b",
    re.IGNORECASE,
)


def _seniority(title: str, description: str) -> Seniority:
    if _INTERN_TITLE.search(title):
        return Seniority.INTERN
    years = max_years(description)
    if years is not None:
        return Seniority.ENTRY if years <= 2 else Seniority.MID if years <= 5 else Seniority.SENIOR
    if _SENIOR_TITLE.search(title):
        return Seniority.SENIOR
    if _ENTRY_WORDS.search(f"{title}\n{description}"):
        return Seniority.ENTRY
    return Seniority.UNKNOWN


def compute_facts(job: Job) -> None:
    """Set the facts code can decide; the model only scores fit."""
    job.seniority = _seniority(job.title, job.description_text)
    if job.workplace_type == WorkplaceType.UNKNOWN:
        job.workplace_type = detect_workplace(job.location, job.description_text)
    parsed = parse_salary(job.description_text)
    if parsed:
        job.salary_min, job.salary_max = parsed
        job.salary_currency = "USD"
    job.tags = match_tags(f"{job.title}\n{job.description_text}")


def _salary_line(job: Job) -> str:
    if job.salary_min is None or job.salary_max is None:
        return "not stated"
    return f"${job.salary_min:,}–${job.salary_max:,}/year"


def build_user_message(job: Job) -> str:
    # Job has no loaded company relationship, so company name is omitted.
    # the model inferred seniority from salary, so hide salary when seniority is unknown
    salary = "" if job.seniority == Seniority.UNKNOWN else f"Salary: {_salary_line(job)}\n"
    return (
        f"Location check: {_LOCATION_LABEL[_location_class(job)]}\n"
        f"Seniority: {job.seniority.value}\n"
        f"Workplace: {job.workplace_type.value}\n"
        f"{salary}"
        f"Technologies named: {', '.join(job.tags or []) or 'none'}\n"
        f"Title: {job.title}\n"
        f"Location: {job.location or 'not stated'}\n\n"
        f"{job.description_text[:_MAX_DESCRIPTION_CHARS]}"
    )


async def classify_job(
    client: httpx.AsyncClient, model: str, job: Job, system: str = SYSTEM_PROMPT
) -> Classification:
    return await chat_json(
        client,
        model=model,
        system=system,
        user=build_user_message(job),
        schema=Classification,
    )


def apply_classification(job: Job, c: Classification, now: datetime) -> None:
    job.fit_score = c.fit_score
    job.fit_reason = c.fit_reason
    # shortcut: Job stores only the joined location string, not the source country, so a
    # country-only signal is missed; upgrade if a non-US job slips past.
    if _location_class(job) == "other":
        job.fit_score = min(c.fit_score, 10)
        if job.fit_score < c.fit_score:
            job.fit_reason += " Capped at 10: located outside the US."
    if (
        job.seniority == Seniority.INTERN
        and job.fit_score > 25
        and not _GRAD_ELIGIBLE.search(job.description_text)
    ):
        job.fit_score = 25
        job.fit_reason += " Capped at 25: internship."
    job.classification_status = ClassificationStatus.CLASSIFIED
    job.prompt_version = PROMPT_VERSION
    job.classified_at = now


def mark_unclassified(job: Job, now: datetime) -> None:
    job.classification_status = ClassificationStatus.UNCLASSIFIED
    job.prompt_version = PROMPT_VERSION
    job.classified_at = now


class ClassifyCounts(BaseModel):
    classified: int = 0
    unclassified: int = 0
    stopped: bool = False


async def classify_pending(
    session: AsyncSession, client: httpx.AsyncClient, model: str
) -> ClassifyCounts:
    counts = ClassifyCounts()
    # shortcut: loads all pending jobs at once, fine for hundreds; batch when it reaches thousands.
    jobs = (
        (
            await session.execute(
                select(Job)
                .where(Job.classification_status == ClassificationStatus.PENDING)
                .order_by(Job.id)
            )
        )
        .scalars()
        .all()
    )
    for done, job in enumerate(jobs, start=1):
        compute_facts(job)
        try:
            c = await classify_job(client, model, job)
        except LLMOutputError as exc:
            logger.warning("job %d unclassified: %s", job.id, exc)
            mark_unclassified(job, utcnow())
            counts.unclassified += 1
        except OllamaUnavailableError as exc:
            logger.error("ollama unavailable at job %d, stopping: %s", job.id, exc)
            await session.rollback()  # drop the facts computed for this job; it stays pending
            counts.stopped = True
            break
        else:
            apply_classification(job, c, utcnow())
            counts.classified += 1
        await session.commit()
        if done % 25 == 0:
            logger.info("classified %d of %d pending jobs", done, len(jobs))
    return counts
