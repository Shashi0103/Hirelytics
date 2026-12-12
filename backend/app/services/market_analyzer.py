"""Demand, employer concentration, confidence scoring, and hiring outlook analytics."""

from collections import Counter
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Set

from app.agent.schemas import (
    ConfidenceLevel,
    DemandAnalysis,
    EmployerCount,
    HiringOutlook,
    OutlookCategory,
    RecencyBucket,
)
from app.config import Settings, get_settings


def _parse_iso_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def analyze_demand(
    postings: List[Dict[str, Any]],
    reference_date: Optional[date] = None,
    top_n_employers: int = 10,
) -> DemandAnalysis:
    """Compute demand volume, posting recency distribution, and employer concentration."""
    total = len(postings)
    ref_day = reference_date or date.today()

    last_7 = 0
    last_30 = 0
    bucket_8_30 = 0
    bucket_30_plus = 0
    undated = 0

    employer_counter: Counter[str] = Counter()

    for p in postings:
        company = str(p.get("company") or "Undisclosed Employer").strip() or "Undisclosed Employer"
        employer_counter[company] += 1

        posted = _parse_iso_date(p.get("posted_date"))
        if posted is None:
            undated += 1
            continue
        age_days = max(0, (ref_day - posted).days)
        if age_days <= 7:
            last_7 += 1
            last_30 += 1
        elif age_days <= 30:
            last_30 += 1
            bucket_8_30 += 1
        else:
            bucket_30_plus += 1

    top_employers: List[EmployerCount] = []
    for company, count in employer_counter.most_common(top_n_employers):
        share = round((count / total) * 100.0, 1) if total > 0 else 0.0
        top_employers.append(
            EmployerCount(
                company=company,
                posting_count=count,
                share_pct=share,
            )
        )

    recency_distribution = [
        RecencyBucket(label="Last 7 days", count=last_7),
        RecencyBucket(label="8-30 days", count=bucket_8_30),
        RecencyBucket(label="30+ days", count=bucket_30_plus),
        RecencyBucket(label="Undated", count=undated),
    ]

    return DemandAnalysis(
        total_unique_postings=total,
        posted_last_7_days=last_7,
        posted_last_30_days=last_30,
        top_employers=top_employers,
        recency_distribution=recency_distribution,
    )


def compute_overall_confidence(
    posting_count: int,
    distinct_employers: int,
    salary_disclosure_ratio: float,
    settings: Optional[Settings] = None,
) -> ConfidenceLevel:
    """Deterministic confidence scoring based on volume, employer diversity, and completeness."""
    cfg = settings or get_settings()
    score = 0

    if posting_count >= cfg.high_confidence_min_postings:
        score += 2
    elif posting_count >= cfg.medium_confidence_min_postings:
        score += 1

    if distinct_employers >= cfg.high_confidence_min_employers:
        score += 2
    elif distinct_employers >= cfg.medium_confidence_min_employers:
        score += 1

    if salary_disclosure_ratio >= cfg.high_confidence_min_salary_disclosure:
        score += 2
    elif salary_disclosure_ratio >= cfg.medium_confidence_min_salary_disclosure:
        score += 1

    if score >= 5:
        return "High"
    if score >= 3:
        return "Medium"
    return "Low"


def compute_deterministic_hiring_outlook(
    demand: DemandAnalysis,
    salary_disclosure_pct: float,
    top_skills_count: int,
    distinct_employers: int,
    confidence: ConfidenceLevel,
) -> HiringOutlook:
    """Deterministic baseline hiring outlook aligned with assessment definitions."""
    total = demand.total_unique_postings
    recent_ratio = (demand.posted_last_7_days / total) if total > 0 else 0.0

    category: OutlookCategory
    if total == 0:
        category = "Hard to fill"
        reason = "Zero matching postings were returned; niche specificity or thin local market requires broadening."
    elif total >= 40 and distinct_employers >= 10 and (recent_ratio >= 0.45 or top_skills_count >= 12):
        category = "Competitive"
        reason = (
            f"{total} active postings across {distinct_employers} employers indicate multi-employer "
            "competition where compensation and clear skill positioning matter."
        )
    elif total < 12 or (distinct_employers <= 4 and salary_disclosure_pct < 20.0):
        category = "Hard to fill"
        reason = (
            f"Limited observed market volume ({total} postings across {distinct_employers} employers) "
            "suggests scarce or highly specialized talent requiring targeted sourcing."
        )
    elif salary_disclosure_pct >= 35.0 and recent_ratio < 0.35:
        category = "Favourable"
        reason = (
            f"Steady volume ({total} postings) with transparent compensation ({salary_disclosure_pct:.0f}% "
            "disclosed) indicates a balanced, navigable hiring market."
        )
    else:
        category = "Competitive"
        reason = (
            f"{total} postings across {distinct_employers} employers reflect active demand requiring "
            "competitive pay bands and focused outreach."
        )

    return HiringOutlook(
        category=category,
        one_line_reason=reason,
        confidence=confidence,
    )


def count_distinct_named_employers(postings: List[Dict[str, Any]]) -> int:
    """Count distinct employers excluding 'Undisclosed Employer'."""
    names: Set[str] = set()
    for p in postings:
        comp = str(p.get("company") or "").strip()
        if comp and comp.lower() != "undisclosed employer":
            names.add(comp.lower())
    return len(names)
