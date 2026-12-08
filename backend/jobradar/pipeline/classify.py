import hashlib
import re
from datetime import datetime
from pathlib import Path

import httpx

from jobradar.db.models import ClassificationStatus, Job, Seniority, WorkplaceType
from jobradar.llm.client import chat_json
from jobradar.llm.schemas import Classification
from jobradar.pipeline.location import LocationClass, classify_location
from jobradar.pipeline.prefilter import max_years
from jobradar.pipeline.salary import annualize, parse_salary

_ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = _ROOT / "jobradar" / "llm" / "prompts"
PROMPT_NAME = "classify_v4"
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

_TAG_ALIASES = {
    "postgres": "postgresql",
    "golang": "go",
    "k8s": "kubernetes",
    "js": "javascript",
    "nodejs": "node.js",
}
_SENIOR_TITLE = re.compile(r"\b(?:senior|sr\.?|staff|principal|lead)\b", re.IGNORECASE)


def _location_class(job: Job) -> LocationClass:
    return classify_location([job.location] if job.location else [], None)


def _in_text(spelling: str, text: str) -> bool:
    # shortcut: "Go" at the start of a sentence still matches; upgrade if invented go tags show up.
    flags = 0 if spelling == "go" else re.IGNORECASE
    word = "Go" if spelling == "go" else re.escape(spelling)
    return re.search(rf"(?<![\w+#.]){word}(?![\w+#])", text, flags) is not None


def _tag_in_text(tag: str, text: str) -> bool:
    spellings = [tag, *(a for a, canon in _TAG_ALIASES.items() if canon == tag)]
    return any(_in_text(s, text) for s in spellings)


def _seniority(model: Seniority, title: str, description: str) -> Seniority:
    if model == Seniority.INTERN:
        return model
    years = max_years(description)
    if years is not None:
        return Seniority.ENTRY if years <= 2 else Seniority.MID if years <= 5 else Seniority.SENIOR
    if _SENIOR_TITLE.search(title):
        return Seniority.SENIOR
    # senior needs a title word or 6+ years
    return Seniority.UNKNOWN if model == Seniority.SENIOR else model


def build_user_message(job: Job) -> str:
    # Job has no loaded company relationship, so company name is omitted.
    return (
        f"Location check: {_LOCATION_LABEL[_location_class(job)]}\n"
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
    job.seniority = _seniority(c.seniority, job.title, job.description_text)
    job.fit_score = c.fit_score
    job.fit_reason = c.fit_reason
    # shortcut: Job stores only the joined location string, not the source country, so a
    # country-only signal is missed; upgrade if a non-US job slips past.
    if _location_class(job) == "other":
        job.fit_score = min(c.fit_score, 10)
        if job.fit_score < c.fit_score:
            job.fit_reason += " Capped at 10: located outside the US."
    # dict.fromkeys dedupes and keeps order
    text = f"{job.title}\n{job.description_text}"
    tags = dict.fromkeys(
        _TAG_ALIASES.get(t.strip().lower(), t.strip().lower()) for t in c.tags if t.strip()
    )
    job.tags = [t for t in tags if _tag_in_text(t, text)][:10]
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
