import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from jobradar.db.models import Source, WorkplaceType
from jobradar.pipeline.location import classify_location
from jobradar.pipeline.normalize import normalize

FIX = Path(__file__).parent / "fixtures"


def _load(name: str) -> Any:
    return json.loads((FIX / name).read_text(encoding="utf-8"))


GREENHOUSE = _load("greenhouse_jobs.json")["jobs"]
LEVER = _load("lever_postings.json")
ASHBY = _load("ashby_jobs.json")["jobs"]


def _check_text(text: str) -> None:
    assert text
    assert "<" not in text and ">" not in text
    assert "&lt;" not in text and "&amp;" not in text and "&nbsp;" not in text


@pytest.mark.parametrize("item", GREENHOUSE)
def test_greenhouse_fixture(item: dict[str, Any]) -> None:
    n = normalize(Source.GREENHOUSE, item)
    assert n.title == item["title"]
    assert n.url == item["absolute_url"]
    assert n.location == item["location"]["name"]
    assert item["location"]["name"] in n.locations
    assert n.posted_at is not None and n.posted_at.tzinfo is None
    _check_text(n.description_text)


def test_greenhouse_posted_at_utc() -> None:
    n = normalize(
        Source.GREENHOUSE, {**GREENHOUSE[0], "first_published": "2026-10-22T12:22:46-04:00"}
    )
    assert n.posted_at == datetime(2026, 10, 22, 16, 22, 46)


def test_greenhouse_remote() -> None:
    n = normalize(Source.GREENHOUSE, {**GREENHOUSE[0], "location": {"name": "Remote - US"}})
    assert n.workplace_type == WorkplaceType.REMOTE


@pytest.mark.parametrize("item", LEVER)
def test_lever_fixture(item: dict[str, Any]) -> None:
    n = normalize(Source.LEVER, item)
    assert n.title == item["text"]
    assert n.url == item["hostedUrl"]
    assert n.location == item["categories"].get("location")
    assert n.country == item["country"]
    assert n.workplace_type == WorkplaceType.HYBRID
    assert n.posted_at == datetime.fromtimestamp(int(item["createdAt"]) / 1000, UTC).replace(
        tzinfo=None
    )
    assert n.description_text and "<" not in n.description_text


@pytest.mark.parametrize("item", ASHBY)
def test_ashby_fixture(item: dict[str, Any]) -> None:
    n = normalize(Source.ASHBY, item)
    assert n.title == item["title"]
    assert n.url == item["jobUrl"]
    assert n.location == item["location"]
    assert n.posted_at is not None and n.posted_at.tzinfo is None
    assert n.country == item["address"]["postalAddress"]["addressCountry"]
    _check_text(n.description_text)


def test_ashby_html_fallback_and_secondary() -> None:
    item = {
        **ASHBY[0],
        "descriptionPlain": None,
        "descriptionHtml": "<p>Hello &amp; welcome</p><ul><li>one</li><li>two</li></ul>",
        "secondaryLocations": [{"location": "Berlin"}],
    }
    n = normalize(Source.ASHBY, item)
    assert n.description_text == "Hello & welcome\n\none\n\ntwo"
    assert n.locations == [ASHBY[0]["location"], "Berlin"]


def test_unsupported_source() -> None:
    with pytest.raises(ValueError):
        normalize(Source.ADZUNA, {})


@pytest.mark.parametrize(
    ("source", "item", "key"),
    [
        (Source.GREENHOUSE, GREENHOUSE[0], "title"),
        (Source.GREENHOUSE, GREENHOUSE[0], "absolute_url"),
        (Source.LEVER, LEVER[0], "hostedUrl"),
        (Source.ASHBY, ASHBY[0], "jobUrl"),
    ],
)
def test_missing_field(source: Source, item: dict[str, Any], key: str) -> None:
    bad = {k: v for k, v in item.items() if k != key}
    with pytest.raises(ValueError):
        normalize(source, bad)


@pytest.mark.parametrize(
    ("locations", "country", "expected"),
    [
        (["Remote - US"], None, "us"),
        (["Remote (US)"], None, "us"),
        (["US-Remote"], None, "us"),
        (["Remote - India"], None, "other"),
        (["Remote - Canada"], None, "other"),
        (["Europe"], None, "other"),
        (["EMEA"], None, "other"),
        (["North America"], None, "unclear"),
        (["Americas"], None, "unclear"),
        (["Hybrid"], None, "unclear"),
        (["Anywhere"], None, "unclear"),
        ([""], None, "unclear"),
        ([], None, "unclear"),
        (["Remote"], None, "us"),
        (["London"], "GB", "other"),
        (["London"], None, "other"),
        (["Anywhere"], "United States", "us"),
        (["Berlin"], "USA", "us"),
        (["Austin, TX"], None, "us"),
        (["Austin"], None, "us"),
        (["Austria"], None, "other"),
        (["Indianapolis, IN"], None, "us"),
        (["Bangalore, India"], None, "other"),
        (["Georgia"], None, "us"),
        (["New Mexico"], None, "us"),
        (["Mexico City"], None, "other"),
        (["New York, NY"], None, "us"),
        (["San Francisco, CA"], None, "us"),
        (["Washington, DC"], None, "us"),
        (["London; New York"], None, "us"),
        (["Toronto or Remote - Canada"], None, "other"),
        (["Berlin / Paris"], None, "other"),
        (["Remote - UK"], None, "other"),
        (["Remote - EU"], None, "other"),
        (["Berlin", "Denver"], None, "us"),
        (["Taiwan", "Taiwan Locations"], None, "other"),
        (["Taiwan", "TW-Taipei City"], None, "other"),
        (["Taipei,Taiwan", "Taiwan Locations"], None, "other"),
        (["Bucharest", "RO-Bucharest"], None, "other"),
        (["Remote - Estonia"], None, "other"),
        (["Middle East", "Dubai", "United Arab Emirates", "Saudi Arabia", "Riyadh"], None, "other"),
        (["Hong Kong"], None, "other"),
        (["Istanbul"], None, "other"),
        (["Cape Town, South Africa"], None, "other"),
        (["Remote, Global"], None, "unclear"),
        (["Remote, AMER"], None, "unclear"),
        (["Dubai", "New York, NY"], None, "us"),
    ],
)
def test_classify_location(locations: list[str], country: str | None, expected: str) -> None:
    assert classify_location(locations, country) == expected
