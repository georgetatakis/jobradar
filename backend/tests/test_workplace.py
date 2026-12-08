import pytest

from jobradar.db.models import WorkplaceType as W
from jobradar.pipeline.workplace import detect_workplace


@pytest.mark.parametrize(
    ("location", "expected"),
    [
        ("Remote - US", W.REMOTE),
        ("Hybrid", W.HYBRID),
        ("In-Office", W.ONSITE),
        ("Onsite", W.ONSITE),
        ("On-site", W.ONSITE),
    ],
)
def test_location_only(location: str, expected: W) -> None:
    assert detect_workplace(location, "") == expected


def test_location_beats_text() -> None:
    assert detect_workplace("Remote - US", "3 days in office") == W.REMOTE


def test_location_naming_several_falls_to_text() -> None:
    assert detect_workplace("Remote or On-site", "Hybrid role") == W.HYBRID


def test_none_location() -> None:
    assert detect_workplace(None, "This is a fully remote role") == W.REMOTE


@pytest.mark.parametrize(
    "text",
    [
        "3 days in office",
        "2-3 days in the office",
        "We work 3 days a week in office",
        "in office 2 days per week",
        "A hybrid setup",
    ],
)
def test_hybrid_phrases(text: str) -> None:
    assert detect_workplace("London", text) == W.HYBRID


def test_mixed_signals() -> None:
    assert detect_workplace(None, "Remote-friendly perks. 3 days in office.") == W.HYBRID
    assert detect_workplace(None, "Remote tools, but the job is on-site") == W.ONSITE
    assert detect_workplace(None, "Hybrid, some remote weeks") == W.HYBRID


def test_five_days_is_onsite() -> None:
    assert detect_workplace(None, "5 days in office") == W.ONSITE


@pytest.mark.parametrize(
    "text", ["Manage remote access for users", "remote sensing data", "lead remote teams"]
)
def test_remote_exclusions(text: str) -> None:
    assert detect_workplace(None, text) == W.UNKNOWN


def test_no_signal() -> None:
    assert detect_workplace("Berlin", "Write Python.") == W.UNKNOWN
