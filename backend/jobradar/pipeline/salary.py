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
    for m in _PATTERN.finditer(text):
        lo = float(m["a"].replace(",", ""))
        hi = float(m["b"].replace(",", "")) if m["b"] else lo
        if m["kb"] and not m["ka"]:
            lo *= 1000
            hi *= 1000
        else:
            lo *= 1000 if m["ka"] else 1
            hi *= 1000 if m["kb"] else 1
        period = _period(m["unit"])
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
