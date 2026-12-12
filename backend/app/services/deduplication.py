"""Posting deduplication service using API ID, normalized URL, and metadata fallback."""

import re
from typing import Any, Dict, List, Set, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.agent.schemas import JobPosting

_WS_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s]")
_TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "ref", "click_id"}


def _norm_text(value: str) -> str:
    lowered = _PUNCT_RE.sub(" ", (value or "").lower())
    return _WS_RE.sub(" ", lowered).strip()


def normalize_url(url: str | None) -> str | None:
    """Normalize a job URL by removing tracking query params and trailing slashes."""
    if not url:
        return None
    raw = url.strip()
    if not raw:
        return None
    try:
        parsed = urlparse(raw)
        if not parsed.scheme or not parsed.netloc:
            return raw.lower().rstrip("/")
        filtered_qs = [
            (k, v)
            for k, v in parse_qsl(parsed.query, keep_blank_values=True)
            if k.lower() not in _TRACKING_PARAMS
        ]
        cleaned = parsed._replace(
            scheme=parsed.scheme.lower(),
            netloc=parsed.netloc.lower(),
            path=parsed.path.rstrip("/") or "/",
            query=urlencode(filtered_qs),
            fragment="",
        )
        return urlunparse(cleaned)
    except Exception:
        return raw.lower().rstrip("/")


def deduplicate_postings(
    postings: List[JobPosting | Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Deduplicate postings by:
    1. API job ID (+ source)
    2. Normalized job URL
    3. Fallback normalized (title, company, location)

    Preserves the richer posting when duplicates collide? Keeps first valid occurrence
    (and merges missing salary/URL if a duplicate carries more detail).
    """
    seen_ids: Set[str] = set()
    seen_urls: Set[str] = set()
    seen_signatures: Set[Tuple[str, str, str]] = set()

    unique: List[Dict[str, Any]] = []
    by_key_index: Dict[str, int] = {}

    dup_by_id = 0
    dup_by_url = 0
    dup_by_sig = 0

    for item in postings:
        data = item.model_dump() if isinstance(item, JobPosting) else dict(item)
        job_id = str(data.get("id") or "").strip()
        source = str(data.get("source") or "Adzuna").strip().lower()
        id_key = f"{source}:{job_id}" if job_id else ""

        norm_url = normalize_url(data.get("source_url"))
        sig = (
            _norm_text(str(data.get("title") or "")),
            _norm_text(str(data.get("company") or "")),
            _norm_text(str(data.get("location") or "")),
        )

        existing_idx: int | None = None
        if id_key and id_key in seen_ids:
            dup_by_id += 1
            existing_idx = by_key_index.get(f"id:{id_key}")
        elif norm_url and norm_url in seen_urls:
            dup_by_url += 1
            existing_idx = by_key_index.get(f"url:{norm_url}")
        elif sig[0] and sig in seen_signatures:
            dup_by_sig += 1
            existing_idx = by_key_index.get(f"sig:{sig}")

        if existing_idx is not None:
            # Enrich missing fields on retained posting without double counting
            kept = unique[existing_idx]
            if kept.get("salary_min") is None and data.get("salary_min") is not None:
                kept["salary_min"] = data.get("salary_min")
                kept["salary_max"] = data.get("salary_max")
                kept["period"] = data.get("period", kept.get("period"))
                kept["currency"] = data.get("currency", kept.get("currency"))
            if not kept.get("description") and data.get("description"):
                kept["description"] = data["description"]
            continue

        idx = len(unique)
        unique.append(data)
        if id_key:
            seen_ids.add(id_key)
            by_key_index[f"id:{id_key}"] = idx
        if norm_url:
            seen_urls.add(norm_url)
            by_key_index[f"url:{norm_url}"] = idx
        if sig[0]:
            seen_signatures.add(sig)
            by_key_index[f"sig:{sig}"] = idx

    stats = {
        "input_count": len(postings),
        "unique_count": len(unique),
        "duplicates_removed": len(postings) - len(unique),
        "dup_by_id": dup_by_id,
        "dup_by_url": dup_by_url,
        "dup_by_signature": dup_by_sig,
    }
    return unique, stats
