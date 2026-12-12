"""Tests for deterministic salary normalization, missing salaries, and statistics."""

from app.services.salary_analyzer import analyze_compensation


def test_salary_statistics_and_period_annualization():
    postings = [
        # $50/hr -> $104,000/yr
        {"id": "1", "salary_min": 50, "salary_max": 50, "currency": "USD", "period": "hourly"},
        # $10,000/mo -> $120,000/yr
        {"id": "2", "salary_min": 10000, "salary_max": 10000, "currency": "USD", "period": "monthly"},
        # Annual $140,000
        {"id": "3", "salary_min": 130000, "salary_max": 150000, "currency": "USD", "period": "annual"},
        # Annual $160,000
        {"id": "4", "salary_min": 160000, "salary_max": 160000, "currency": "USD", "period": "annual"},
        # Missing salary (must NOT be treated as 0)
        {"id": "5", "salary_min": None, "salary_max": None, "currency": "USD", "period": "unknown"},
    ]

    comp = analyze_compensation(postings, target_currency="USD")
    assert comp.total_postings == 5
    assert comp.salary_disclosing_postings == 4
    assert comp.salary_disclosure_pct == 80.0
    assert comp.minimum_salary == 104000.0
    assert comp.maximum_salary == 160000.0
    # Sorted midpoints: [104000, 120000, 140000, 160000] -> median = 130000
    assert comp.median_salary == 130000.0
    assert comp.middle_50_low == comp.q1_salary
    assert comp.middle_50_high == comp.q3_salary


def test_missing_salaries_and_currency_isolation():
    postings = [
        {"id": "1", "salary_min": None, "salary_max": None, "currency": "USD", "period": "unknown"},
        {"id": "2", "salary_min": 0, "salary_max": 0, "currency": "USD", "period": "annual"},
        # Non-USD currency should be excluded rather than mixed without exchange rate
        {"id": "3", "salary_min": 1500000, "salary_max": 2000000, "currency": "INR", "period": "annual"},
    ]

    comp = analyze_compensation(postings, target_currency="USD")
    assert comp.salary_disclosing_postings == 0
    assert comp.median_salary is None
    assert comp.salary_disclosure_pct == 0.0
    assert comp.excluded_non_comparable_count == 1
