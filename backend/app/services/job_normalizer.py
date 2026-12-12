"""Normalization of raw job postings from Adzuna into canonical JobPosting schemas."""

import hashlib
import html
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from app.agent.schemas import JobPosting, SalaryPeriod

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")

_COUNTRY_TO_CURRENCY: Dict[str, str] = {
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

_HOURLY_HINT_RE = re.compile(r"\b(per\s*hour|/\s*hr|hourly|an\s*hour)\b", re.IGNORECASE)
_MONTHLY_HINT_RE = re.compile(r"\b(per\s*month|/\s*mo|monthly|per\s*annum\s*no|lakh|lakhs)\b", re.IGNORECASE)
_DAILY_HINT_RE = re.compile(r"\b(per\s*day|/\s*day|daily\s*rate)\b", re.IGNORECASE)
_WEEKLY_HINT_RE = re.compile(r"\b(per\s*week|/\s*wk|weekly)\b", re.IGNORECASE)


def clean_text(raw: Optional[str]) -> str:
    """Strip HTML tags, unescape entities, and collapse whitespace."""
    if not raw:
        return ""
    unescaped = html.unescape(str(raw))
    no_tags = _TAG_RE.sub(" ", unescaped)
    return _WS_RE.sub(" ", no_tags).strip()


def normalize_date(raw_date: Optional[str]) -> Optional[str]:
    """Normalize ISO timestamp or date string into YYYY-MM-DD."""
    if not raw_date:
        return None
    text = str(raw_date).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(text[:25], fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    # Fallback: extract leading YYYY-MM-DD
    match = re.match(r"^(\d{4}-\d{2}-\d{2})", text)
    return match.group(1) if match else None


def infer_salary_period(
    salary_min: Optional[float],
    salary_max: Optional[float],
    description: str,
    country: str,
    explicit_period: Optional[str] = None,
) -> SalaryPeriod:
    """Infer salary period carefully without masking missing data."""
    if explicit_period and explicit_period.lower() in {"annual", "monthly", "weekly", "daily", "hourly"}:
        return explicit_period.lower()  # type: ignore[return-value]

    val = salary_max or salary_min
    if val is None or val <= 0:
        return "unknown"

    desc = description or ""
    if _HOURLY_HINT_RE.search(desc) and val < 500:
        return "hourly"
    if _DAILY_HINT_RE.search(desc) and 50 <= val <= 2500:
        return "daily"
    if _WEEKLY_HINT_RE.search(desc) and 200 <= val <= 10000:
        return "weekly"

    # Country-aware sanity heuristics for unlabelled Adzuna figures
    c = (country or "us").lower()
    if c in {"us", "gb", "ca", "au", "de", "sg"}:
        if val < 250:
            return "hourly"
        if 250 <= val < 1500 and _DAILY_HINT_RE.search(desc):
            return "daily"
        if 1500 <= val <= 15000 and _MONTHLY_HINT_RE.search(desc):
            return "monthly"
        return "annual"

    if c == "in":
        # Adzuna India typically returns annual INR; very low numbers (< 150,000) could be monthly
        if 5000 <= val < 150000 and ("month" in desc.lower() or "pm" in desc.lower()):
            return "monthly"
        return "annual"

    return "annual"


def _parse_salary_value(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        num = float(value)
        if num <= 0:
            return None
        return round(num, 2)
    except (TypeError, ValueError):
        return None


def _extract_location(raw: Dict[str, Any], fallback_location: str) -> str:
    loc_obj = raw.get("location")
    if isinstance(loc_obj, dict):
        display = clean_text(loc_obj.get("display_name"))
        if display:
            return display
        areas = loc_obj.get("area")
        if isinstance(areas, list) and areas:
            return ", ".join(str(a) for a in reversed(areas[:3]) if a)
    elif isinstance(loc_obj, str) and loc_obj.strip():
        return clean_text(loc_obj)
    return clean_text(fallback_location) or "Undisclosed Location"


def _extract_company(raw: Dict[str, Any]) -> str:
    comp_obj = raw.get("company")
    if isinstance(comp_obj, dict):
        name = clean_text(comp_obj.get("display_name"))
        if name:
            return name
    elif isinstance(comp_obj, str) and comp_obj.strip():
        return clean_text(comp_obj)
    return "Undisclosed Employer"


def normalize_adzuna_posting(
    raw: Dict[str, Any],
    country: str = "us",
    fallback_location: str = "",
) -> Optional[JobPosting]:
    """Convert one raw Adzuna job dict into a validated JobPosting schema."""
    title = clean_text(raw.get("title"))
    if not title:
        return None

    company = _extract_company(raw)
    location = _extract_location(raw, fallback_location)
    description = clean_text(raw.get("description"))
    source_url = raw.get("redirect_url") or raw.get("source_url") or raw.get("adref")
    if source_url is not None:
        source_url = str(source_url).strip() or None

    raw_id = raw.get("id")
    if raw_id is not None and str(raw_id).strip():
        job_id = str(raw_id).strip()
    else:
        digest = hashlib.sha1(f"{title}|{company}|{location}|{source_url or ''}".encode("utf-8")).hexdigest()[:16]
        job_id = f"adzuna-{digest}"

    s_min = _parse_salary_value(raw.get("salary_min"))
    s_max = _parse_salary_value(raw.get("salary_max"))
    if s_min is not None and s_max is not None and s_max < s_min:
        s_min, s_max = s_max, s_min

    period = infer_salary_period(
        salary_min=s_min,
        salary_max=s_max,
        description=description,
        country=country,
        explicit_period=raw.get("period"),
    )

    currency = (
        str(raw.get("currency")).upper()
        if raw.get("currency")
        else _COUNTRY_TO_CURRENCY.get(country.lower(), "USD")
    )
    if s_min is None and s_max is None:
        period = "unknown"

    raw_pred = raw.get("salary_is_predicted")
    is_predicted: Optional[bool] = None
    if raw_pred is not None:
        is_predicted = str(raw_pred) in {"1", "true", "True"}

    return JobPosting(
        id=job_id,
        title=title,
        company=company,
        location=location,
        description=description,
        salary_min=s_min,
        salary_max=s_max,
        currency=currency,
        period=period,
        posted_date=normalize_date(raw.get("created") or raw.get("posted_date")),
        source_url=source_url,
        source=str(raw.get("source") or "Adzuna"),
        raw_salary_is_predicted=is_predicted,
    )


def normalize_postings_batch(
    raw_results: List[Dict[str, Any]],
    country: str = "us",
    fallback_location: str = "",
) -> Tuple[List[JobPosting], int]:
    """Normalize a list of raw job postings, returning (valid_postings, skipped_count)."""
    normalized: List[JobPosting] = []
    skipped = 0
    for item in raw_results:
        if not isinstance(item, dict):
            skipped += 1
            continue
        posting = normalize_adzuna_posting(item, country=country, fallback_location=fallback_location)
        if posting is None:
            skipped += 1
            continue
        normalized.append(posting)
    return normalized, skipped
