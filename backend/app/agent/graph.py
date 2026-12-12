"""LangGraph StateGraph compilation with MemorySaver checkpointer and conditional routing."""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agent.nodes import (
    analysis_node,
    batch_analysis_node,
    brief_generation_node,
    clarification_node,
    fetch_jobs_node,
    intake_node,
    merge_analysis_node,
    search_planning_node,
    sufficiency_check_node,
    validation_node,
)
from app.agent.routing import route_after_intake, route_after_sufficiency
from app.agent.state import HirelyticsState


def build_hirelytics_graph(checkpointer=None):
    """Build and compile the Hirelytics Talent Market Research StateGraph."""
    workflow = StateGraph(HirelyticsState)

    # Register all 10 required nodes
    workflow.add_node("intake_node", intake_node)
    workflow.add_node("clarification_node", clarification_node)
    workflow.add_node("search_planning_node", search_planning_node)
    workflow.add_node("fetch_jobs_node", fetch_jobs_node)
    workflow.add_node("sufficiency_check_node", sufficiency_check_node)
    workflow.add_node("analysis_node", analysis_node)
    workflow.add_node("batch_analysis_node", batch_analysis_node)
    workflow.add_node("merge_analysis_node", merge_analysis_node)
    workflow.add_node("brief_generation_node", brief_generation_node)
    workflow.add_node("validation_node", validation_node)

    # Entry edge
    workflow.add_edge(START, "intake_node")

    # Conditional Edge 1: Clarification decision
    workflow.add_conditional_edges(
        "intake_node",
        route_after_intake,
        {
            "clarification_node": "clarification_node",
            "search_planning_node": "search_planning_node",
        },
    )

    # Resume path from clarification -> search planning
    workflow.add_edge("clarification_node", "search_planning_node")

    # Planning -> Fetching -> Sufficiency check
    workflow.add_edge("search_planning_node", "fetch_jobs_node")
    workflow.add_edge("fetch_jobs_node", "sufficiency_check_node")

    # Conditional Edge 2: Posting sufficiency (broaden up to 2 retries, batch >200 via Send, or standard analysis)
    workflow.add_conditional_edges(
        "sufficiency_check_node",
        route_after_sufficiency,
        ["fetch_jobs_node", "analysis_node", "batch_analysis_node"],
    )

    # Batch workers fan-in -> merge_analysis_node
    workflow.add_edge("batch_analysis_node", "merge_analysis_node")

    # Both analysis branches converge -> brief_generation_node
    workflow.add_edge("analysis_node", "brief_generation_node")
    workflow.add_edge("merge_analysis_node", "brief_generation_node")

    # Brief -> Validation -> END
    workflow.add_edge("brief_generation_node", "validation_node")
    workflow.add_edge("validation_node", END)

    memory = checkpointer if checkpointer is not None else MemorySaver()
    return workflow.compile(checkpointer=memory)


# Singleton compiled graph with shared in-memory checkpointer for FastAPI session continuity
_shared_checkpointer = MemorySaver()
hirelytics_graph = build_hirelytics_graph(checkpointer=_shared_checkpointer)
