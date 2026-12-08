import re
from typing import Literal

LocationClass = Literal["us", "other", "unclear"]

_STATE_NAMES = [
    "alabama", "alaska", "arizona", "arkansas", "california", "colorado", "connecticut",
    "delaware", "florida", "georgia", "hawaii", "idaho", "illinois", "indiana", "iowa",
    "kansas", "kentucky", "louisiana", "maine", "maryland", "massachusetts", "michigan",
    "minnesota", "mississippi", "missouri", "montana", "nebraska", "nevada", "new hampshire",
    "new jersey", "new mexico", "new york", "north carolina", "north dakota", "ohio",
    "oklahoma", "oregon", "pennsylvania", "rhode island", "south carolina", "south dakota",
    "tennessee", "texas", "utah", "vermont", "virginia", "washington", "west virginia",
    "wisconsin", "wyoming", "district of columbia",
]  # fmt: skip
_STATE_CODES = set(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ "
    "NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()
)
_US_CITIES = [
    "new york", "nyc", "san francisco", "sf bay area", "seattle", "austin", "boston", "chicago",
    "los angeles", "denver", "atlanta", "washington dc", "miami", "dallas", "houston",
    "portland", "san diego", "san jose", "philadelphia", "phoenix", "pittsburgh", "raleigh",
    "salt lake city", "minneapolis", "nashville",
]  # fmt: skip
_OTHER_PLACES = [
    "canada", "mexico", "brazil", "united kingdom", "england", "scotland", "ireland", "germany",
    "france", "spain", "portugal", "netherlands", "poland", "sweden", "denmark", "norway",
    "finland", "switzerland", "austria", "italy", "czech", "romania", "israel", "india",
    "singapore", "japan", "australia", "new zealand", "china", "korea", "philippines",
    "argentina", "colombia", "chile", "european union",
    "london", "toronto", "vancouver", "dublin", "berlin", "paris", "amsterdam", "bangalore",
    "bengaluru", "sydney", "tokyo", "tel aviv", "manchester", "madrid", "barcelona", "lisbon",
    "warsaw", "sao paulo", "mexico city", "montreal", "munich", "zurich", "stockholm",
    "hyderabad", "pune", "europe", "emea", "apac", "latam",
    "taiwan", "taipei", "bucharest", "estonia", "tallinn", "united arab emirates", "uae",
    "dubai", "abu dhabi", "saudi arabia", "riyadh", "middle east", "qatar", "doha", "hong kong",
    "vietnam", "thailand", "bangkok", "indonesia", "jakarta", "malaysia", "kuala lumpur",
    "pakistan", "bangladesh", "sri lanka", "south africa", "cape town", "johannesburg",
    "nigeria", "lagos", "kenya", "nairobi", "egypt", "turkey", "turkiye", "istanbul", "greece",
    "belgium", "brussels", "luxembourg", "ukraine", "kyiv", "hungary", "budapest", "latvia",
    "lithuania", "serbia", "belgrade", "bulgaria", "sofia", "croatia", "slovakia", "slovenia",
    "uruguay", "costa rica", "prague", "krakow", "copenhagen", "oslo", "helsinki",
    "edinburgh",
]  # fmt: skip


def _any_word(words: list[str]) -> re.Pattern[str]:
    return re.compile(r"\b(?:" + "|".join(re.escape(w) for w in words) + r")\b", re.IGNORECASE)


_STATE_RE = _any_word(_STATE_NAMES)
_CITY_RE = _any_word(_US_CITIES)
_OTHER_RE = _any_word(_OTHER_PLACES)
_US_EXPLICIT_RE = re.compile(r"united states|\busa\b|u\.s\.", re.IGNORECASE)
# case-sensitive: lowercase "us"/"eu"/"uk" are ordinary words
_US_TOKEN_RE = re.compile(r"\bUS\b")
_OTHER_CODE_RE = re.compile(r"\b(?:EU|UK)\b")
_STATE_CODE_RE = re.compile(r",\s*([A-Z]{2})\b")
_SPLIT_RE = re.compile(r";|/|\||\s+or\s+", re.IGNORECASE)
_US_COUNTRIES = {"us", "usa", "united states", "united states of america"}


def _classify_part(part: str) -> LocationClass:
    if _US_EXPLICIT_RE.search(part) or _US_TOKEN_RE.search(part):
        return "us"
    if _STATE_RE.search(part):  # before other places so "New Mexico" is not "Mexico"
        return "us"
    if _OTHER_RE.search(part) or _OTHER_CODE_RE.search(part):
        return "other"
    code = _STATE_CODE_RE.search(part)
    if (code and code.group(1) in _STATE_CODES) or _CITY_RE.search(part):
        return "us"
    if part.strip(" -()").lower() == "remote":
        return "us"
    return "unclear"


def classify_location(locations: list[str], country: str | None) -> LocationClass:
    if country and country.strip():
        return "us" if country.strip().lower() in _US_COUNTRIES else "other"
    results = {
        _classify_part(part) for loc in locations for part in _SPLIT_RE.split(loc) if part.strip()
    }
    if "us" in results:
        return "us"
    return "other" if "other" in results else "unclear"
