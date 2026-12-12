"""Input validation, location/country mapping, and confidence threshold helpers."""

from typing import Dict, Optional, Tuple


# Common city/region/country mappings to Adzuna 2-letter country codes and default currencies.
_INDIAN_LOCATIONS = {
    "india",
    "bangalore",
    "bengaluru",
    "mumbai",
    "delhi",
    "new delhi",
    "hyderabad",
    "pune",
    "chennai",
    "kolkata",
    "gurgaon",
    "gurugram",
    "noida",
    "ahmedabad",
}

_UK_LOCATIONS = {
    "uk",
    "united kingdom",
    "london",
    "manchester",
    "birmingham",
    "edinburgh",
    "bristol",
    "leeds",
    "glasgow",
}

_CANADA_LOCATIONS = {
    "canada",
    "toronto",
    "vancouver",
    "montreal",
    "calgary",
    "ottawa",
    "ontario",
    "british columbia",
}

_AUSTRALIA_LOCATIONS = {
    "australia",
    "sydney",
    "melbourne",
    "brisbane",
    "perth",
    "adelaide",
}

_GERMANY_LOCATIONS = {
    "germany",
    "berlin",
    "munich",
    "frankfurt",
    "hamburg",
}

_SINGAPORE_LOCATIONS = {"singapore"}

_US_BROAD_REGIONS = {
    "us",
    "usa",
    "united states",
    "texas",
    "california",
    "new york state",
    "florida",
    "illinois",
    "washington state",
    "massachusetts",
    "georgia",
    "north carolina",
    "virginia",
    "colorado",
    "ohio",
    "pennsylvania",
}

_GENERIC_AMBIGUOUS_ROLES = {
    "engineer",
    "developer",
    "programmer",
    "analyst",
    "manager",
    "consultant",
    "designer",
    "architect",
    "specialist",
    "associate",
    "director",
    "lead",
    "technician",
    "coordinator",
    "intern",
}

_COUNTRY_TO_DEFAULT_CURRENCY: Dict[str, str] = {
    "us": "USD",
    "in": "INR",
    "gb": "GBP",
    "ca": "CAD",
    "au": "AUD",
    "de": "EUR",
    "sg": "SGD",
    "fr": "EUR",
    "nl": "EUR",
}


def infer_country_and_currency(
    location: str,
    explicit_currency: Optional[str] = None,
    default_country: str = "us",
) -> Tuple[str, str, Optional[str]]:
    """Infer Adzuna country code and currency from location with explicit assumption tracking."""
    loc_lower = (location or "").strip().lower()
    tokens = {t.strip() for t in loc_lower.replace(",", " ").split() if t.strip()}

    country = default_country.lower()
    if any(k in loc_lower for k in _INDIAN_LOCATIONS):
        country = "in"
    elif any(k in loc_lower for k in _UK_LOCATIONS):
        country = "gb"
    elif any(k in loc_lower for k in _CANADA_LOCATIONS):
        country = "ca"
    elif any(k in loc_lower for k in _AUSTRALIA_LOCATIONS):
        country = "au"
    elif any(k in loc_lower for k in _GERMANY_LOCATIONS):
        country = "de"
    elif any(k in loc_lower for k in _SINGAPORE_LOCATIONS):
        country = "sg"
    elif "texas" in tokens or "tx" in tokens or "usa" in tokens or "us" in tokens:
        country = "us"

    default_curr = _COUNTRY_TO_DEFAULT_CURRENCY.get(country, "USD")
    if explicit_currency and explicit_currency.strip():
        return country, explicit_currency.strip().upper(), None

    assumption = (
        f"Defaulted currency to {default_curr} based on target location '{location}' "
        f"(not explicitly specified by user)."
    )
    return country, default_curr, assumption


def is_role_ambiguous(role: str) -> bool:
    """Deterministic check for clearly underspecified generic role titles."""
    cleaned = " ".join((role or "").strip().lower().split())
    if not cleaned or len(cleaned) < 3:
        return True
    return cleaned in _GENERIC_AMBIGUOUS_ROLES


def is_location_ambiguous(location: str) -> bool:
    """Deterministic check for missing or overly broad state/country-only locations."""
    cleaned = " ".join((location or "").strip().lower().split())
    if not cleaned or len(cleaned) < 2:
        return True
    if cleaned in {"remote", "anywhere", "global"}:
        return False
    return cleaned in _US_BROAD_REGIONS or cleaned in {"india", "uk", "united kingdom", "canada", "australia"}
