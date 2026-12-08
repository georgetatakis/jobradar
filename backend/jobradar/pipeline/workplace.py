"""Decide workplace_type from location and posting text when the source gave none."""

import re

from jobradar.db.models import WorkplaceType

# shortcut: regexes only, no negation ("not remote") or section awareness, so a
# benefits blurb can still sway the result; upgrade to the LLM when eval shows misses.
_HYBRID = re.compile(
    r"\bhybrid\b"
    r"|\b[1-4](?:\s*(?:-|to)\s*[1-4])?\s+days?\s+(?:a|per|each)?\s*(?:week\s+)?(?:in|at|from)\s+(?:the\s+|our\s+)?office"
    r"|\bin[- ]office\s+(?:for\s+)?[1-4]\s+days?",
    re.I,
)
_ONSITE = re.compile(
    r"\bon-?site\b|\bin-office\b|\bin office\b|\bin[- ]person\b|\boffice-based\b",
    re.I,
)
# Not about where the job is done: "remote access", "remote sensing", "remote teams"...
_REMOTE = re.compile(
    r"\bremote(?:ly)?\b(?!\s+(?:access|sensing|teams?|desktop|control|servers?|monitoring))",
    re.I,
)
_LOCATION_PATTERNS = {
    WorkplaceType.REMOTE: _REMOTE,
    WorkplaceType.HYBRID: re.compile(r"\bhybrid\b", re.I),
    WorkplaceType.ONSITE: _ONSITE,
}


def detect_workplace(location: str | None, text: str) -> WorkplaceType:
    if location:
        found = [t for t, rx in _LOCATION_PATTERNS.items() if rx.search(location)]
        if len(found) == 1:
            return found[0]
    if _HYBRID.search(text):
        return WorkplaceType.HYBRID
    if _ONSITE.search(text):
        return WorkplaceType.ONSITE
    if _REMOTE.search(text):
        return WorkplaceType.REMOTE
    return WorkplaceType.UNKNOWN
