import hashlib
import re
from collections.abc import Callable
from datetime import UTC, datetime
from html import unescape
from html.parser import HTMLParser
from typing import Any

from pydantic import BaseModel

from jobradar.db.models import Source, WorkplaceType

_SUFFIXES = {"inc", "llc", "ltd", "corp", "corporation", "co", "gmbh"}


def normalize_company_name(name: str) -> str:
    words = re.sub(r"[^\w\s]", "", name.lower()).split()
    while words and words[-1] in _SUFFIXES:
        words.pop()
    return " ".join(words)


def _squash(text: str | None) -> str:
    return " ".join(re.sub(r"[^\w\s]", "", (text or "").lower()).split())


def dedupe_key(company_normalized_name: str, title: str, location: str | None) -> str:
    parts = (company_normalized_name, title, location)
    return hashlib.sha256("|".join(_squash(x) for x in parts).encode()).hexdigest()


class NormalizedPosting(BaseModel):
    title: str
    location: str | None
    locations: list[str]
    country: str | None
    workplace_type: WorkplaceType
    description_text: str
    url: str
    posted_at: datetime | None


_BLOCK_TAGS = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip += 1
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(re.sub(r"<[^>]*$", "", html))  # drop a tag cut off by truncation
    parser.close()
    text = "".join(parser.parts).replace("\xa0", " ")
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _req(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing required field: {key}")
    return value


def _parse_iso(value: Any) -> datetime | None:
    if not value:
        return None
    dt = datetime.fromisoformat(str(value))  # ValueError on bad input
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt


def _locations(*items: Any) -> list[str]:
    seen: dict[str, None] = {}
    for item in items:
        if isinstance(item, str) and item.strip():
            seen[item.strip()] = None
    return list(seen)


def _workplace(value: Any) -> WorkplaceType:
    key = str(value or "").lower().replace("-", "").replace("_", "").replace(" ", "")
    try:
        return WorkplaceType(key)
    except ValueError:
        return WorkplaceType.UNKNOWN


def _greenhouse_text(content: str) -> str:
    # some postings are escaped twice (links inside paragraphs), so repeat until no tags remain
    text = unescape(content)
    for _ in range(3):
        text = html_to_text(text)
        if not re.search(r"</?[a-z][^>]*>", text):
            break
        text = unescape(text)
    return text


def _greenhouse(p: dict[str, Any]) -> NormalizedPosting:
    loc = (p.get("location") or {}).get("name")
    offices = [o.get("name") for o in p.get("offices") or []]
    workplace = WorkplaceType.REMOTE if "remote" in (loc or "").lower() else WorkplaceType.UNKNOWN
    return NormalizedPosting(
        title=_req(p, "title"),
        location=loc,
        locations=_locations(loc, *offices),
        country=None,
        workplace_type=workplace,
        description_text=_greenhouse_text(p.get("content") or ""),
        url=_req(p, "absolute_url"),
        posted_at=_parse_iso(p.get("first_published")),
    )


def _lever(p: dict[str, Any]) -> NormalizedPosting:
    cats = p.get("categories") or {}
    loc = cats.get("location")
    created = p.get("createdAt")
    posted = (
        datetime.fromtimestamp(int(created) / 1000, UTC).replace(tzinfo=None) if created else None
    )
    parts = [p.get("descriptionPlain"), p.get("additionalPlain")]
    return NormalizedPosting(
        title=_req(p, "text"),
        location=loc,
        locations=_locations(loc, *(cats.get("allLocations") or [])),
        country=p.get("country"),
        workplace_type=_workplace(p.get("workplaceType")),
        description_text="\n\n".join(x.strip() for x in parts if x and x.strip()),
        url=_req(p, "hostedUrl"),
        posted_at=posted,
    )


def _ashby(p: dict[str, Any]) -> NormalizedPosting:
    loc = p.get("location")
    secondary = [
        s.get("location") if isinstance(s, dict) else s for s in p.get("secondaryLocations") or []
    ]
    country = (((p.get("address") or {}).get("postalAddress")) or {}).get("addressCountry")
    plain = p.get("descriptionPlain")
    return NormalizedPosting(
        title=_req(p, "title"),
        location=loc,
        locations=_locations(loc, *secondary),
        country=country,
        workplace_type=_workplace(p.get("workplaceType")),
        description_text=plain.strip() if plain else html_to_text(p.get("descriptionHtml") or ""),
        url=_req(p, "jobUrl"),
        posted_at=_parse_iso(p.get("publishedAt")),
    )


_NORMALIZERS: dict[Source, Callable[[dict[str, Any]], NormalizedPosting]] = {
    Source.GREENHOUSE: _greenhouse,
    Source.LEVER: _lever,
    Source.ASHBY: _ashby,
}


def normalize(source: Source, payload: dict[str, Any]) -> NormalizedPosting:
    func = _NORMALIZERS.get(source)
    if func is None:
        raise ValueError(f"unsupported source: {source}")
    try:
        return func(payload)
    except (TypeError, AttributeError) as exc:
        raise ValueError(f"malformed {source} payload: {exc}") from exc
