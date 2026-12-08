import re

_HOURS_PER_YEAR = 2080
_MONTHS_PER_YEAR = 12

_NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
_UNIT = (
    r"/\s?(?:yr|year|hr|hour|mo|month)\b|per\s(?:year|hour|month)|an?\s(?:year|hour|month)"
    r"|annually|annual|hourly|monthly"
)
_PATTERN = re.compile(
    rf"\$\s?(?P<a>{_NUM})(?:\s?(?P<ka>k)\b)?"
    rf"(?:\s*(?:[-–—]|to)\s*\$?\s?(?P<b>{_NUM})(?:\s?(?P<kb>k)\b)?)?"
    r"(?!\s?(?:million|billion|[mb]\b))"
    rf"(?:\s{{0,3}}(?:USD\s{{0,3}})?(?P<unit>{_UNIT}))?",
    re.IGNORECASE,
)
# "132,948.00-189,927.00 USD": no "$", so the trailing USD is required. U+FFFD is a bad-decode dash.
_USD_PATTERN = re.compile(
    rf"(?<![\d,.$])(?P<a>{_NUM})\s?[-–—\ufffd]\s?(?P<b>{_NUM})\s?USD\b",
    re.IGNORECASE,
)
# Unit stated just before the amount: "monthly rate for this internship is $12,500".
_PRE_UNIT = re.compile(
    r"\b(?P<unit>hourly|monthly|annual|yearly)\s(?:rate|pay|salary|wage)\b[^.$\d]{0,40}?\b(?:is|of)\s*$",
    re.IGNORECASE,
)
_BOUNDS = {"hour": (7, 500), "month": (1_000, 60_000), "year": (20_000, 1_000_000)}


def annualize(value: float | int | None, period: str | None) -> int | None:
    if value is None:
        return None
    if period == "hour":
        return round(value * _HOURS_PER_YEAR)
    if period == "month":
        return round(value * _MONTHS_PER_YEAR)
    return round(value)


def _period(unit: str | None) -> str | None:
    if unit is None:
        return None
    u = unit.lower()
    if "yr" in u or "year" in u or "annual" in u:
        return "year"
    return "month" if "mo" in u else "hour"


def parse_salary(text: str) -> tuple[int, int] | None:
    """Annual USD (min, max) from posting text, or None if nothing reliable is found."""
    found: list[tuple[int, int]] = []
    for m in sorted(
        [*_PATTERN.finditer(text), *_USD_PATTERN.finditer(text)], key=lambda x: x.start()
    ):
        g = m.groupdict()
        lo = float(m["a"].replace(",", ""))
        hi = float(m["b"].replace(",", "")) if m["b"] else lo
        if g.get("kb") and not g.get("ka"):
            lo *= 1000
            hi *= 1000
        else:
            lo *= 1000 if g.get("ka") else 1
            hi *= 1000 if g.get("kb") else 1
        period = _period(g.get("unit"))
        if period is None and (pre := _PRE_UNIT.search(text[max(0, m.start() - 80) : m.start()])):
            period = _period(pre["unit"])
        if period is None:
            # shortcut: unitless single amounts are skipped (bonus/funding noise); upgrade if
            # postings state bare single salaries.
            if m["b"] is None or min(lo, hi) < _BOUNDS["year"][0]:
                continue
            period = "year"
        low, high = _BOUNDS[period]
        if not (low <= lo <= high and low <= hi <= high):
            continue
        a, b = annualize(lo, period), annualize(hi, period)
        if a is not None and b is not None:
            found.append((min(a, b), max(a, b)))
    if not found:
        return None
    return min(f[0] for f in found), max(f[1] for f in found)
