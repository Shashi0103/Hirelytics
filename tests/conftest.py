"""Pytest configuration and shared fixtures for Hirelytics tests."""

import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

# Ensure backend/ is importable as `app.*`
_REPO_ROOT = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.config import get_settings  # noqa: E402


@pytest.fixture(autouse=True)
def isolate_settings(monkeypatch):
    """Ensure unit tests do not accidentally depend on host .env credentials."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("ADZUNA_APP_ID", "")
    monkeypatch.setenv("ADZUNA_APP_KEY", "")
    monkeypatch.setenv("TARGET_POSTING_COUNT", "10")
    monkeypatch.setenv("MAX_SEARCH_RETRIES", "2")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def make_mock_adzuna_results(
    count: int = 12,
    role: str = "Data Analyst",
    location: str = "Bangalore",
    currency: str = "INR",
    include_salaries: bool = True,
) -> List[Dict[str, Any]]:
    """Generate deterministic mock Adzuna API raw result dicts for unit tests."""
    results: List[Dict[str, Any]] = []
    for i in range(1, count + 1):
        sal_min = (800000 + i * 50000) if (include_salaries and i % 3 != 0) else None
        sal_max = (1200000 + i * 60000) if sal_min is not None else None
        results.append(
            {
                "id": f"mock-job-{i}",
                "title": f"{role} {i}",
                "company": {"display_name": f"TechCorp {(i % 5) + 1}"},
                "location": {"display_name": location},
                "description": (
                    f"Seeking a {role} with Python, SQL, Postgres, Tableau, "
                    "and Amazon Web Services experience. Build ETL pipelines and REST APIs."
                ),
                "salary_min": sal_min,
                "salary_max": sal_max,
                "currency": currency,
                "created": "2026-12-10T10:00:00Z",
                "redirect_url": f"https://jobs.example.com/posting/{i}?utm_source=adzuna",
            }
        )
    return results
