"""LangChain @tool wrapping the Adzuna Jobs API for Gemini tool calling."""

from typing import Any, Dict

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.services.job_normalizer import normalize_postings_batch
from app.tools.adzuna_tool import AdzunaAPIError, fetch_adzuna_jobs_page


class SearchJobsInput(BaseModel):
    """Schema for Gemini tool calling arguments on search_jobs."""

    query: str = Field(..., description="Job title or role keywords to search, e.g. 'Data Analyst'")
    location: str = Field(..., description="City, metro area, state, or region, e.g. 'Austin, Texas' or 'Bangalore'")
    page: int = Field(default=1, ge=1, le=5, description="1-based page number of results")
    country: str = Field(
        default="us",
        description="2-letter Adzuna country code: 'us', 'in', 'gb', 'ca', 'au', 'de', 'sg'",
    )


@tool("search_jobs", args_schema=SearchJobsInput)
def search_jobs(query: str, location: str, page: int = 1, country: str = "us") -> Dict[str, Any]:
    """Search real job postings using the Adzuna Jobs API and return normalized JobPosting records."""
    try:
        raw_payload = fetch_adzuna_jobs_page(
            query=query,
            location=location,
            page=page,
            country=country,
            results_per_page=50,
        )
    except (AdzunaAPIError, ValueError) as exc:
        return {
            "status": "error",
            "query": query,
            "location": location,
            "country": country,
            "page": page,
            "total_api_count": 0,
            "postings": [],
            "error": str(exc),
        }

    raw_results = raw_payload.get("results") or []
    normalized, skipped = normalize_postings_batch(
        raw_results=raw_results,
        country=country,
        fallback_location=location,
    )

    return {
        "status": "ok",
        "query": query,
        "location": location,
        "country": country,
        "page": page,
        "total_api_count": int(raw_payload.get("count") or len(raw_results)),
        "skipped_invalid": skipped,
        "postings": [p.model_dump() for p in normalized],
        "error": None,
    }
