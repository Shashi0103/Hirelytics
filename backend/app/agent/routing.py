"""Conditional edge routing functions for the Hirelytics LangGraph StateGraph."""

from typing import List, Union

from langgraph.types import Send

from app.agent.state import BatchWorkerState, HirelyticsState
from app.config import get_settings


def route_after_intake(state: HirelyticsState) -> str:
    """Conditional edge 1: Is the hiring request sufficiently clear?"""
    if state.get("clarification_needed") and not state.get("clarification_completed"):
        return "clarification_node"
    return "search_planning_node"


def route_after_sufficiency(state: HirelyticsState) -> Union[str, List[Send]]:
    """Conditional edge 2: Are enough postings available, or broaden (max 2 retries), or batch (>200)?"""
    if not state.get("sufficiency_met", True):
        return "fetch_jobs_node"

    unique_postings = state.get("unique_postings") or []
    cfg = get_settings()
    batch_chunks = state.get("batch_chunks") or []

    if len(unique_postings) > cfg.batch_size and batch_chunks:
        total_batches = len(batch_chunks)
        return [
            Send(
                "batch_analysis_node",
                BatchWorkerState(
                    batch_index=idx,
                    total_batches=total_batches,
                    postings_chunk=chunk,
                    role=str(state.get("role") or ""),
                    currency=str(state.get("currency") or "USD"),
                ),
            )
            for idx, chunk in enumerate(batch_chunks)
        ]

    return "analysis_node"
