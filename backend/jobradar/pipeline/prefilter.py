import re

from jobradar.config import SearchProfileConfig
from jobradar.pipeline.location import classify_location
from jobradar.pipeline.normalize import NormalizedPosting

_MTS = re.compile(r"member of technical staff", re.IGNORECASE)
_NUM = r"(\d{1,2})"
_YEARS_RE = re.compile(
    rf"\b{_NUM}\s*\+?(?:\s*(?:-|–|to)\s*{_NUM}\s*\+?)?\s*(?:years?|yrs?)\b"
    r"(?=(?:\s+[^\s.]+){0,5}\s+experience\b)",  # up to 5 words, same sentence
    re.IGNORECASE,
)


def _find(words: list[str], title: str) -> str | None:
    for w in words:
        # exact phrase only: hyphen/space variants must each be listed in the profile
        if re.search(rf"\b{re.escape(w)}\b", title, re.IGNORECASE):
            return w
    return None


def max_years(text: str) -> int | None:
    # shortcut: "preferred" years count as required; refine if this drops good jobs
    values = [int(m.group(1)) for m in _YEARS_RE.finditer(text) if 1 <= int(m.group(1)) <= 30]
    return max(values) if values else None


def _check(posting: NormalizedPosting, profile: SearchProfileConfig) -> str | None:
    if _find(profile.keywords, posting.title) is None:
        return "title: no keyword"
    hit = _find(profile.exclude_keywords, _MTS.sub("", posting.title))
    if hit:
        return f"title: {hit}"
    if profile.regions:
        c = classify_location(posting.locations, posting.country)
        if c != "unclear" and c not in profile.regions:
            return f"region: {c} ({posting.location})"
    if profile.max_years_experience is not None:
        years = max_years(posting.description_text)
        if years is not None and years > profile.max_years_experience:
            return f"experience: {years}+ years"
    return None


def prefilter(posting: NormalizedPosting, profiles: list[SearchProfileConfig]) -> str | None:
    active = [p for p in profiles if p.active]
    if not active:
        return None
    reasons = [_check(posting, p) for p in active]
    if None in reasons:
        return None
    return (reasons[0] or "")[:100]
