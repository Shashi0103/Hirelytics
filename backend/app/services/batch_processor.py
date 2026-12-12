"""Batch processing for >200 postings without naive median averaging or double counting."""

from datetime import date
from typing import Any, Dict, List, Optional, Set, Tuple

from app.agent.schemas import CompensationAnalysis, DemandAnalysis, SkillInsight
from app.services.market_analyzer import analyze_demand
from app.services.salary_analyzer import (
    compute_compensation_from_observations,
    extract_salary_observations,
)
from app.services.skill_analyzer import aggregate_skill_counts, extract_skills_per_posting


def split_into_batches(postings: List[Dict[str, Any]], batch_size: int = 200) -> List[List[Dict[str, Any]]]:
    """Split postings into chunks of at most `batch_size` (<= 200)."""
    effective_size = max(1, min(200, batch_size))
    return [postings[i : i + effective_size] for i in range(0, len(postings), effective_size)]


def analyze_single_batch(
    batch_index: int,
    total_batches: int,
    postings_chunk: List[Dict[str, Any]],
    target_currency: str = "USD",
    llm: Optional[Any] = None,
) -> Dict[str, Any]:
    """Analyze one batch of <= 200 postings, preserving raw observations for exact global merge."""
    observations, excluded_curr, salary_notes = extract_salary_observations(
        postings_chunk,
        target_currency=target_currency,
    )
    posting_skills_map, used_gemini, skill_warning = extract_skills_per_posting(
        postings_chunk,
        llm=llm,
    )

    # Convert sets to lists so LangGraph state remains JSON-serializable across checkpoints
    serializable_skills = {pid: sorted(list(skills)) for pid, skills in posting_skills_map.items()}

    return {
        "batch_index": batch_index,
        "total_batches": total_batches,
        "posting_count": len(postings_chunk),
        "salary_observations": observations,
        "excluded_non_comparable": excluded_curr,
        "salary_notes": salary_notes,
        "posting_skills": serializable_skills,
        "used_gemini_skills": used_gemini,
        "skill_warning": skill_warning,
    }


def merge_batch_results(
    unique_postings: List[Dict[str, Any]],
    batch_results: List[Dict[str, Any]],
    target_currency: str = "USD",
    reference_date: Optional[date] = None,
) -> Tuple[DemandAnalysis, CompensationAnalysis, List[SkillInsight], List[str]]:
    """Merge batch outputs and recompute global statistics from preserved observations.

    - Never averages batch medians: pools exact annualized salary observations and runs NumPy/Pandas.
    - Never double-counts skills or employers: deduplicates by posting_id across batches.
    """
    demand = analyze_demand(unique_postings, reference_date=reference_date)

    pooled_observations: List[Dict[str, float]] = []
    total_excluded = 0
    seen_notes: Set[str] = set()
    ordered_notes: List[str] = []
    warnings: List[str] = []

    merged_posting_skills: Dict[str, Set[str]] = {}

    for br in sorted(batch_results, key=lambda x: int(x.get("batch_index", 0))):
        pooled_observations.extend(br.get("salary_observations") or [])
        total_excluded += int(br.get("excluded_non_comparable") or 0)
        for note in br.get("salary_notes") or []:
            if note not in seen_notes:
                seen_notes.add(note)
                ordered_notes.append(note)
        warn = br.get("skill_warning")
        if warn and warn not in warnings:
            warnings.append(warn)
        for pid, skill_list in (br.get("posting_skills") or {}).items():
            if pid not in merged_posting_skills:
                merged_posting_skills[pid] = set()
            merged_posting_skills[pid].update(skill_list)

    compensation = compute_compensation_from_observations(
        observations=pooled_observations,
        total_postings=len(unique_postings),
        target_currency=target_currency,
        excluded_non_comparable=total_excluded,
        normalization_notes=ordered_notes,
    )

    skills = aggregate_skill_counts(
        posting_skills=merged_posting_skills,
        total_unique_postings=len(unique_postings),
    )

    return demand, compensation, skills, warnings
