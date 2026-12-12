"""Tests for Adzuna API normalization, deduplication, error handling, and @tool wrapper."""

import httpx

from app.config import Settings
from app.services.deduplication import deduplicate_postings
from app.services.job_normalizer import normalize_adzuna_posting
from app.tools.adzuna_tool import AdzunaAPIError, fetch_adzuna_jobs_page
from app.tools.jobs_search import search_jobs


def test_job_normalization_handles_missing_and_swapped_salaries():
    raw_missing = {
        "id": "job-101",
        "title": "<b>Senior Python Engineer</b>",
        "company": {"display_name": "Acme Corp"},
        "location": {"display_name": "Austin, Texas"},
        "description": "<p>Build APIs with FastAPI &amp; PostgreSQL.</p>",
        "created": "2026-12-10T12:34:56Z",
        "redirect_url": "https://adzuna.example/job/101",
    }
    p = normalize_adzuna_posting(raw_missing, country="us")
    assert p is not None
    assert p.title == "Senior Python Engineer"
    assert p.company == "Acme Corp"
    assert p.salary_min is None
    assert p.salary_max is None
    assert p.period == "unknown"
    assert p.posted_date == "2026-12-10"

    raw_swapped_hourly = {
        "id": "job-102",
        "title": "Contract Data Analyst",
        "company": "ContractCo",
        "location": "Dallas, Texas",
        "description": "Pay rate $65 per hour on W2.",
        "salary_min": 75,
        "salary_max": 55,
    }
    p2 = normalize_adzuna_posting(raw_swapped_hourly, country="us")
    assert p2 is not None
    assert p2.salary_min == 55
    assert p2.salary_max == 75
    assert p2.period == "hourly"


def test_deduplication_by_id_url_and_signature():
    postings = [
        {
            "id": "1",
            "title": "Data Analyst",
            "company": "Alpha Inc",
            "location": "Bangalore",
            "source_url": "https://jobs.example.com/1?utm_source=adzuna",
            "source": "Adzuna",
        },
        # Duplicate by ID
        {
            "id": "1",
            "title": "Data Analyst",
            "company": "Alpha Inc",
            "location": "Bangalore",
            "source_url": "https://jobs.example.com/different",
            "source": "Adzuna",
        },
        # Duplicate by normalized URL (tracking param stripped)
        {
            "id": "2",
            "title": "Data Analyst II",
            "company": "Alpha Inc",
            "location": "Bangalore",
            "source_url": "https://jobs.example.com/1/",
            "salary_min": 1000000,
            "salary_max": 1400000,
            "source": "Adzuna",
        },
        # Duplicate by normalized (title, company, location)
        {
            "id": "3",
            "title": "Data Analyst!",
            "company": "Alpha Inc",
            "location": "Bangalore",
            "source_url": "https://otherboard.example.com/999",
            "source": "Adzuna",
        },
        # Distinct posting
        {
            "id": "4",
            "title": "BI Analyst",
            "company": "Beta Corp",
            "location": "Bangalore",
            "source_url": "https://jobs.example.com/4",
            "source": "Adzuna",
        },
    ]

    unique, stats = deduplicate_postings(postings)
    assert len(unique) == 2
    assert stats["duplicates_removed"] == 3
    # Enriched salary from duplicate URL record should be preserved
    assert unique[0]["salary_min"] == 1000000


def test_missing_adzuna_credentials_returns_graceful_tool_error():
    res = search_jobs.invoke({"query": "Data Analyst", "location": "Bangalore", "page": 1, "country": "in"})
    assert res["status"] == "error"
    assert res["postings"] == []
    assert "not configured" in res["error"].lower()


def test_adzuna_http_rate_limit_and_timeout_handling(monkeypatch):
    cfg = Settings(ADZUNA_APP_ID="test-id", ADZUNA_APP_KEY="test-key", API_TIMEOUT_SECONDS=1.0)

    class DummyTimeoutClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, *args, **kwargs):
            raise httpx.TimeoutException("timed out")

    monkeypatch.setattr("app.tools.adzuna_tool.httpx.Client", DummyTimeoutClient)
    monkeypatch.setattr("app.utils.retry.time.sleep", lambda _: None)

    try:
        fetch_adzuna_jobs_page("Data Analyst", "Bangalore", country="in", settings=cfg)
        assert False, "Expected AdzunaAPIError on timeout"
    except AdzunaAPIError as exc:
        assert exc.retryable is True
        assert "timed out" in str(exc).lower()
