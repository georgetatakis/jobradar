import hashlib
from datetime import datetime
from pathlib import Path

import httpx

from jobradar.db.models import ClassificationStatus, Job, WorkplaceType
from jobradar.llm.client import chat_json
from jobradar.llm.schemas import Classification
from jobradar.pipeline.location import classify_location
from jobradar.pipeline.salary import annualize, parse_salary

_ROOT = Path(__file__).resolve().parents[2]
PROMPT_PATH = _ROOT / "jobradar" / "llm" / "prompts" / "classify_v1.txt"
PROFILE_PATH = _ROOT.parent / "config" / "target_profile.md"

_PROFILE = PROFILE_PATH.read_text(encoding="utf-8")
SYSTEM_PROMPT = PROMPT_PATH.read_text(encoding="utf-8").replace("{profile}", _PROFILE)
PROMPT_VERSION = "classify_v1-" + hashlib.sha256(_PROFILE.encode("utf-8")).hexdigest()[:8]

# shortcut: 12_000 chars is roughly 3k tokens, which fits num_ctx 8192 with the prompt;
# upgrade when num_ctx grows or long postings lose needed detail (chunk or summarize).
_MAX_DESCRIPTION_CHARS = 12_000


def build_user_message(job: Job) -> str:
    # Job has no loaded company relationship, so company name is omitted.
    return (
        f"Title: {job.title}\n"
        f"Location: {job.location or 'not stated'}\n\n"
        f"{job.description_text[:_MAX_DESCRIPTION_CHARS]}"
    )


async def classify_job(client: httpx.AsyncClient, model: str, job: Job) -> Classification:
    return await chat_json(
        client,
        model=model,
        system=SYSTEM_PROMPT,
        user=build_user_message(job),
        schema=Classification,
    )


def apply_classification(job: Job, c: Classification, now: datetime) -> None:
    job.seniority = c.seniority
    job.fit_score = c.fit_score
    job.fit_reason = c.fit_reason
    # shortcut: Job stores only the joined location string, not the source country, so a
    # country-only signal is missed; upgrade if a non-US job slips past.
    if classify_location([job.location] if job.location else [], None) == "other":
        job.fit_score = min(c.fit_score, 10)
        if job.fit_score < c.fit_score:
            job.fit_reason += " Capped at 10: located outside the US."
    # dict.fromkeys dedupes and keeps order
    job.tags = list(dict.fromkeys(t.strip().lower() for t in c.tags if t.strip()))[:10]
    parsed = parse_salary(job.description_text)
    if parsed:
        job.salary_min, job.salary_max = parsed
        job.salary_currency = "USD"
    else:
        job.salary_currency = c.salary_currency
        job.salary_min = annualize(c.salary_min, c.salary_period)
        job.salary_max = annualize(c.salary_max, c.salary_period)
    if job.workplace_type == WorkplaceType.UNKNOWN:
        job.workplace_type = c.workplace_type
    job.classification_status = ClassificationStatus.CLASSIFIED
    job.prompt_version = PROMPT_VERSION
    job.classified_at = now


def mark_unclassified(job: Job, now: datetime) -> None:
    job.classification_status = ClassificationStatus.UNCLASSIFIED
    job.prompt_version = PROMPT_VERSION
    job.classified_at = now
