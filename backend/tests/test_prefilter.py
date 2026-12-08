import pytest

from jobradar.config import DEFAULT_PROFILES_PATH, SearchProfileConfig, load_search_profiles
from jobradar.db.models import WorkplaceType
from jobradar.pipeline.normalize import NormalizedPosting, dedupe_key
from jobradar.pipeline.prefilter import prefilter

PROFILE = load_search_profiles(DEFAULT_PROFILES_PATH)[0]


def posting(
    title: str = "Backend Engineer",
    locations: list[str] | None = None,
    country: str | None = None,
    description: str = "",
) -> NormalizedPosting:
    locs = ["New York, NY"] if locations is None else locations
    return NormalizedPosting(
        title=title,
        location=locs[0] if locs else None,
        locations=locs,
        country=country,
        workplace_type=WorkplaceType.UNKNOWN,
        description_text=description,
        url="https://example.com/1",
        posted_at=None,
    )


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({}, None),
        ({"title": "Barista"}, "title: no keyword"),
        ({"title": "Senior Backend Engineer"}, "title: senior"),
        ({"title": "Software Engineer III"}, "title: iii"),
        ({"title": "Member of Technical Staff"}, None),
        ({"title": "Staff Engineer"}, "title: staff"),
        ({"title": "Software Engineer, iOS"}, "title: ios"),
        ({"title": "Full-Stack Developer"}, None),
        ({"title": "Database Administrator-ish Sales"}, "title: sales"),
        ({"locations": ["London, UK"]}, "region: other (London, UK)"),
        ({"locations": ["Somewhere"]}, None),
        ({"locations": []}, None),
        ({"locations": ["Toronto"], "country": "US"}, None),
        ({"description": "5+ years of experience with Python"}, "experience: 5+ years"),
        ({"description": "at least 6 years of professional experience"}, "experience: 6+ years"),
        ({"description": "5-7 years experience"}, "experience: 5+ years"),
        ({"description": "5 to 7 years experience"}, "experience: 5+ years"),
        ({"description": "3-5 years of experience"}, None),
        ({"description": "4 years of experience"}, None),
        (
            {"description": "2+ years experience, 7+ years experience preferred"},
            "experience: 7+ years",
        ),
        ({"description": "founded 10 years ago"}, None),
        (
            {"description": "6+ years of hands-on programming experience"},
            "experience: 6+ years",
        ),
        (
            {"description": "7 years of professional software engineering experience"},
            "experience: 7+ years",
        ),
        ({"description": "6 years. Experience with Python is a plus"}, None),
    ],
)
def test_default_profile(kwargs: dict[str, object], expected: str | None) -> None:
    assert prefilter(posting(**kwargs), [PROFILE]) == expected  # type: ignore[arg-type]


def test_no_active_profiles_keeps_everything() -> None:
    assert prefilter(posting(title="Barista"), []) is None
    off = PROFILE.model_copy(update={"active": False})
    assert prefilter(posting(title="Barista"), [off]) is None


def test_any_profile_passes_else_first_reason() -> None:
    other = SearchProfileConfig(name="baristas", keywords=["barista"])
    assert prefilter(posting(title="Barista"), [PROFILE, other]) is None
    assert prefilter(posting(title="Chef"), [PROFILE, other]) == "title: no keyword"
    assert prefilter(posting(title="Senior Chef"), [PROFILE, other]) == "title: no keyword"


def test_reason_truncated() -> None:
    p = posting(locations=["Tel Aviv " + "x" * 200])
    assert len(prefilter(p, [PROFILE]) or "") == 100


def test_dedupe_key_normalizes() -> None:
    a = dedupe_key("acme", "Software Engineer!", "New York,  NY")
    assert a == dedupe_key("ACME", "software engineer", "new york ny")
    assert a != dedupe_key("acme", "software engineer", None)
    assert len(a) == 64
