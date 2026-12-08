import pytest

from jobradar.pipeline.salary import annualize, parse_salary


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Pay: $120,000 - $150,000", (120000, 150000)),
        ("$120k–$150k per year", (120000, 150000)),
        ("$120-150k", (120000, 150000)),
        ("$45/hour", (93600, 93600)),
        ("$45.50 per hour", (94640, 94640)),
        ("$10,000/month", (120000, 120000)),
        ("$8,000 - $9,000 a month", (96000, 108000)),
        ("$150,000 to $180,000 USD annually", (150000, 180000)),
        ("NY: $100,000-$130,000. CA: $120,000-$160,000", (100000, 160000)),
        ("Intern pay $58/hr", (120640, 120640)),
        ("we raised $200M", None),
        ("a $5 billion company", None),
        ("$1,000 signing bonus", None),
        ("401(k) match", None),
        ("$50 stipend", None),
        ("", None),
        ("$10 - $20", None),
        ("The monthly rate for this internship is $12,500 + a housing stipend.", (150000, 150000)),
        ("The hourly rate of $45 applies.", (93600, 93600)),
        ("Annual bonus program. The base is $12,500 total.", None),
        ("base range for this position is 132,948.00–189,927.00 USD", (132948, 189927)),
        ("range is 132,948.00\ufffd189,927.00 USD", (132948, 189927)),
        ("range is 132,948 - 189,927 USD", (132948, 189927)),
        ("range is 132,948-189,927", None),
        ("$275B in annualized spend", None),
        ("up to $10,000 per year toward fertility benefits", None),
    ],
)
def test_parse_salary(text: str, expected: tuple[int, int] | None) -> None:
    assert parse_salary(text) == expected


def test_annualize() -> None:
    assert annualize(None, "hour") is None
    assert annualize(20.5, "hour") == 42640
    assert annualize(3000, "month") == 36000
    assert annualize(70000, None) == 70000
