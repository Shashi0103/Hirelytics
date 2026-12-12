"""Deterministic compensation normalization and statistical analysis using NumPy and Pandas."""

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.agent.schemas import CompensationAnalysis

# Annualization multipliers
_PERIOD_MULTIPLIERS: Dict[str, float] = {
    "annual": 1.0,
    "monthly": 12.0,
    "weekly": 52.0,
    "daily": 260.0,
    "hourly": 2080.0,
}


def annualize_amount(amount: Optional[float], period: str) -> Optional[float]:
    """Convert a salary figure from its stated period to an annualized value."""
    if amount is None or amount <= 0:
        return None
    multiplier = _PERIOD_MULTIPLIERS.get((period or "annual").lower())
    if multiplier is None:
        return None
    return round(float(amount) * multiplier, 2)


def extract_salary_observations(
    postings: List[Dict[str, Any]],
    target_currency: str = "USD",
) -> Tuple[List[Dict[str, float]], int, List[str]]:
    """Extract comparable annualized salary observations without mixing currencies.

    Missing salaries are strictly skipped and never treated as zero.
    """
    target_curr = (target_currency or "USD").upper()
    observations: List[Dict[str, float]] = []
    excluded_non_comparable = 0
    periods_seen = set()
    currencies_excluded = set()

    for p in postings:
        s_min = p.get("salary_min")
        s_max = p.get("salary_max")
        if s_min is None and s_max is None:
            continue

        # Ignore zero or negative placeholder values
        valid_min = float(s_min) if (s_min is not None and float(s_min) > 0) else None
        valid_max = float(s_max) if (s_max is not None and float(s_max) > 0) else None
        if valid_min is None and valid_max is None:
            continue

        curr = str(p.get("currency") or target_curr).upper()
        if curr != target_curr:
            excluded_non_comparable += 1
            currencies_excluded.add(curr)
            continue

        period = str(p.get("period") or "annual").lower()
        if period == "unknown":
            period = "annual"

        ann_min = annualize_amount(valid_min, period)
        ann_max = annualize_amount(valid_max, period)

        if ann_min is None and ann_max is None:
            excluded_non_comparable += 1
            continue

        low = ann_min if ann_min is not None else ann_max  # type: ignore[assignment]
        high = ann_max if ann_max is not None else ann_min  # type: ignore[assignment]
        assert low is not None and high is not None
        if high < low:
            low, high = high, low

        mid = round((low + high) / 2.0, 2)
        periods_seen.add(period)
        observations.append({"min": low, "max": high, "mid": mid})

    notes: List[str] = []
    non_annual = sorted(p for p in periods_seen if p != "annual")
    if non_annual:
        notes.append(
            f"Annualized {', '.join(non_annual)} salary figures using standard work-year factors "
            "(hourly x2080, daily x260, weekly x52, monthly x12)."
        )
    if currencies_excluded:
        notes.append(
            f"Excluded {excluded_non_comparable} posting(s) with non-{target_curr} currencies "
            f"({', '.join(sorted(currencies_excluded))}) to avoid unverified exchange-rate mixing."
        )
    notes.append("Postings without disclosed salaries were excluded from statistics (never treated as zero).")

    return observations, excluded_non_comparable, notes


def compute_compensation_from_observations(
    observations: List[Dict[str, float]],
    total_postings: int,
    target_currency: str = "USD",
    excluded_non_comparable: int = 0,
    normalization_notes: Optional[List[str]] = None,
) -> CompensationAnalysis:
    """Compute exact compensation quartiles, median, and disclosure metrics using Pandas/NumPy."""
    disclosing_count = len(observations)
    disclosure_pct = round((disclosing_count / total_postings) * 100.0, 1) if total_postings > 0 else 0.0

    if disclosing_count == 0:
        return CompensationAnalysis(
            currency=(target_currency or "USD").upper(),
            period="annual",
            minimum_salary=None,
            maximum_salary=None,
            median_salary=None,
            q1_salary=None,
            q3_salary=None,
            middle_50_low=None,
            middle_50_high=None,
            salary_disclosing_postings=0,
            total_postings=total_postings,
            salary_disclosure_pct=0.0,
            excluded_non_comparable_count=excluded_non_comparable,
            normalization_notes=normalization_notes
            or ["No comparable salary disclosures were available in the retrieved postings."],
        )

    df = pd.DataFrame(observations)
    mids = df["mid"].to_numpy(dtype=float)

    min_sal = float(np.min(df["min"].to_numpy(dtype=float)))
    max_sal = float(np.max(df["max"].to_numpy(dtype=float)))
    q1 = float(np.percentile(mids, 25))
    median = float(np.percentile(mids, 50))
    q3 = float(np.percentile(mids, 75))

    return CompensationAnalysis(
        currency=(target_currency or "USD").upper(),
        period="annual",
        minimum_salary=round(min_sal, 2),
        maximum_salary=round(max_sal, 2),
        median_salary=round(median, 2),
        q1_salary=round(q1, 2),
        q3_salary=round(q3, 2),
        middle_50_low=round(q1, 2),
        middle_50_high=round(q3, 2),
        salary_disclosing_postings=disclosing_count,
        total_postings=total_postings,
        salary_disclosure_pct=disclosure_pct,
        excluded_non_comparable_count=excluded_non_comparable,
        normalization_notes=normalization_notes or [],
    )


def analyze_compensation(
    postings: List[Dict[str, Any]],
    target_currency: str = "USD",
) -> CompensationAnalysis:
    """End-to-end compensation analysis for a list of unique postings."""
    observations, excluded, notes = extract_salary_observations(postings, target_currency=target_currency)
    return compute_compensation_from_observations(
        observations=observations,
        total_postings=len(postings),
        target_currency=target_currency,
        excluded_non_comparable=excluded,
        normalization_notes=notes,
    )
