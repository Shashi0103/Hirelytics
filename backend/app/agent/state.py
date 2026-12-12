"""Typed LangGraph state schema for the Hirelytics Talent Market Research Agent."""

import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict


def _merge_lists(left: Optional[List[Any]], right: Optional[List[Any]]) -> List[Any]:
    """Reducer that safely appends list items across parallel Send branches."""
    return [*(left or []), *(right or [])]


class HirelyticsState(TypedDict, total=False):
    """Shared graph state read and updated by every LangGraph node."""

    # Identifiers
    thread_id: str

    # Normalized hiring request inputs
    role: str
    location: str
    seniority: Optional[str]
    experience: Optional[str]
    work_mode: Optional[str]
    currency: str
    country_code: str
    additional_requirements: Optional[str]

    # Clarification / Human-in-the-loop state
    clarification_needed: bool
    clarification_completed: bool
    clarification_questions: List[Dict[str, Any]]
    user_answers: Dict[str, str]
    qa_history: List[Dict[str, str]]

    # Search planning and retrieval state
    search_plan: Dict[str, Any]
    search_queries: List[str]
    postings: List[Dict[str, Any]]
    unique_postings: List[Dict[str, Any]]
    retry_count: int
    maximum_retries: int
    target_postings: int
    sufficiency_met: bool

    # Analysis state
    analysis_results: Dict[str, Any]
    batch_chunks: List[List[Dict[str, Any]]]
    batch_results: Annotated[List[Dict[str, Any]], _merge_lists]

    # Final output & validation
    final_brief: Optional[Dict[str, Any]]
    markdown_report: str
    validation_passed: bool
    validation_errors: List[str]

    # Operational metadata
    execution_status: str
    current_stage: str
    stage_history: List[str]
    error_messages: List[str]
    assumptions: List[str]
    limitations: List[str]
    run_notes: Dict[str, Any]


class BatchWorkerState(TypedDict):
    """Isolated state passed via LangGraph Send API to parallel batch analysis workers."""

    batch_index: int
    total_batches: int
    postings_chunk: List[Dict[str, Any]]
    role: str
    currency: str
