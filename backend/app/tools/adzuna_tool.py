"""Adzuna Jobs API HTTP client with timeouts, rate-limit handling, and error reporting."""

import logging
from typing import Any, Dict, Optional

import httpx

from app.config import Settings, get_settings
from app.utils.retry import RetryExhaustedError, retry_sync

logger = logging.getLogger(__name__)


class AdzunaAPIError(RuntimeError):
    """Structured error raised when Adzuna API cannot be queried."""

    def __init__(self, message: str, status_code: Optional[int] = None, retryable: bool = False):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


class _RetryableHTTPError(Exception):
    """Internal marker for transient HTTP errors that should be retried."""


def fetch_adzuna_jobs_page(
    query: str,
    location: str,
    page: int = 1,
    country: Optional[str] = None,
    results_per_page: int = 50,
    settings: Optional[Settings] = None,
) -> Dict[str, Any]:
    """Fetch a single page of live job postings from the Adzuna Jobs API.

    Raises AdzunaAPIError if credentials are missing or the upstream API fails.
    """
    cfg = settings or get_settings()
    if not cfg.has_adzuna_credentials:
        raise AdzunaAPIError(
            "Adzuna API credentials (ADZUNA_APP_ID and ADZUNA_APP_KEY) are not configured.",
            status_code=401,
            retryable=False,
        )

    clean_query = (query or "").strip()
    clean_location = (location or "").strip()
    if not clean_query:
        raise ValueError("Search query cannot be empty.")

    target_country = (country or cfg.adzuna_country or "us").strip().lower()
    page_num = max(1, int(page))
    per_page = max(1, min(50, int(results_per_page)))

    url = f"{cfg.adzuna_base_url.rstrip('/')}/{target_country}/search/{page_num}"
    params: Dict[str, Any] = {
        "app_id": cfg.adzuna_app_id,
        "app_key": cfg.adzuna_app_key,
        "results_per_page": per_page,
        "what": clean_query,
        "content-type": "application/json",
    }
    if clean_location and clean_location.lower() not in {"remote", "anywhere", "all"}:
        params["where"] = clean_location

    def _do_request() -> Dict[str, Any]:
        try:
            with httpx.Client(timeout=cfg.api_timeout_seconds) as client:
                response = client.get(url, params=params)
        except httpx.TimeoutException as exc:
            raise _RetryableHTTPError(f"Adzuna request timed out after {cfg.api_timeout_seconds}s") from exc
        except httpx.RequestError as exc:
            raise _RetryableHTTPError(f"Adzuna network error: {exc}") from exc

        if response.status_code == 429:
            raise _RetryableHTTPError("Adzuna rate limit exceeded (HTTP 429).")
        if response.status_code >= 500:
            raise _RetryableHTTPError(f"Adzuna server error (HTTP {response.status_code}).")
        if response.status_code in (401, 403):
            raise AdzunaAPIError(
                f"Adzuna authentication failed (HTTP {response.status_code}). Check ADZUNA_APP_ID / ADZUNA_APP_KEY.",
                status_code=response.status_code,
                retryable=False,
            )
        if response.status_code >= 400:
            raise AdzunaAPIError(
                f"Adzuna API rejected query (HTTP {response.status_code}): {response.text[:200]}",
                status_code=response.status_code,
                retryable=False,
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise AdzunaAPIError("Adzuna returned invalid JSON response.", status_code=502, retryable=False) from exc

        if not isinstance(payload, dict) or "results" not in payload:
            raise AdzunaAPIError("Adzuna response missing expected 'results' field.", status_code=502, retryable=False)

        return payload

    try:
        return retry_sync(
            _do_request,
            max_attempts=3,
            base_delay=0.8,
            max_delay=4.0,
            retryable_exceptions=(_RetryableHTTPError,),
            operation_name=f"Adzuna search ({clean_query} @ {clean_location}, p{page_num})",
        )
    except RetryExhaustedError as exc:
        raise AdzunaAPIError(str(exc), status_code=503, retryable=True) from exc
