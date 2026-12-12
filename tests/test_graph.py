"""Tests for LangGraph StateGraph, conditional routing, retries, and Pydantic validation."""

from langgraph.checkpoint.memory import MemorySaver

from app.agent.graph import build_hirelytics_graph
from app.agent.schemas import TalentMarketBrief


def test_clear_request_skips_clarification_and_produces_validated_brief(monkeypatch):
    """Clear request ('Data Analyst, Bangalore') skips interrupt() and completes."""
    from tests.conftest import make_mock_adzuna_results

    mock_postings = make_mock_adzuna_results(
        count=14, role="Data Analyst", location="Bangalore", currency="INR"
    )

    def fake_fetch(query, location, page=1, country="us", results_per_page=50, settings=None):
        return {"count": len(mock_postings), "results": mock_postings}

    monkeypatch.setattr("app.tools.jobs_search.fetch_adzuna_jobs_page", fake_fetch)

    graph = build_hirelytics_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "test-clear-001"}}

    result = graph.invoke(
        {
            "thread_id": "test-clear-001",
            "role": "Data Analyst",
            "location": "Bangalore",
            "seniority": "Mid-level",
            "currency": "INR",
            "target_postings": 10,
            "maximum_retries": 2,
        },
        config=config,
    )

    assert result["clarification_needed"] is False
    assert result["validation_passed"] is True
    assert result["retry_count"] == 0
    assert result["execution_status"] in {"completed", "completed_with_warnings"}

    brief = TalentMarketBrief.model_validate(result["final_brief"])
    assert brief.postings_analyzed == 14
    assert brief.compensation_analysis.currency == "INR"
    assert brief.hiring_outlook.category in {"Favourable", "Competitive", "Hard to fill"}
    assert "Data Analyst" in brief.markdown_report
    assert "## Executive Summary" in brief.markdown_report


def test_search_broadening_respects_maximum_two_retries(monkeypatch):
    """When retrieved postings stay below target, graph retries at most 2 times."""
    call_counter = {"count": 0}

    def fake_fetch_sparse(query, location, page=1, country="us", results_per_page=50, settings=None):
        call_counter["count"] += 1
        return {
            "count": 2,
            "results": [
                {
                    "id": "sparse-1",
                    "title": "Niche Quantum Architect",
                    "company": {"display_name": "Quantum Labs"},
                    "location": {"display_name": "Austin, Texas"},
                    "description": "Python and AWS experience required.",
                    "salary_min": 150000,
                    "salary_max": 180000,
                    "created": "2026-12-10T09:00:00Z",
                    "redirect_url": "https://example.com/sparse-1",
                }
            ],
        }

    monkeypatch.setattr("app.tools.jobs_search.fetch_adzuna_jobs_page", fake_fetch_sparse)

    graph = build_hirelytics_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "test-retry-cap"}}

    result = graph.invoke(
        {
            "thread_id": "test-retry-cap",
            "role": "Quantum Systems Architect",
            "location": "Austin, Texas",
            "currency": "USD",
            "target_postings": 50,
            "maximum_retries": 2,
        },
        config=config,
    )

    assert result["retry_count"] == 2
    assert result["validation_passed"] is True
    brief = TalentMarketBrief.model_validate(result["final_brief"])
    assert brief.run_notes.retry_count == 2
    assert any("below the configured target" in lim for lim in brief.limitations)


def test_fetch_jobs_node_executes_gemini_tool_calls(monkeypatch):
    """Verify fetch_jobs_node binds search_jobs and executes LLM-emitted tool calls."""
    from types import SimpleNamespace
    from app.agent.nodes import fetch_jobs_node
    from tests.conftest import make_mock_adzuna_results

    mock_postings = make_mock_adzuna_results(
        count=5, role="Data Analyst", location="Bangalore", currency="INR"
    )
    monkeypatch.setattr(
        "app.tools.jobs_search.fetch_adzuna_jobs_page",
        lambda *args, **kwargs: {"count": 5, "results": mock_postings},
    )

    class FakeBoundLLM:
        def invoke(self, messages):
            return SimpleNamespace(
                tool_calls=[
                    {
                        "id": "call_1",
                        "name": "search_jobs",
                        "args": {"query": "Data Analyst", "location": "Bangalore", "page": 1, "country": "in"},
                    }
                ]
            )

    class FakeLLM:
        def bind_tools(self, tools):
            assert any(t.name == "search_jobs" for t in tools)
            return FakeBoundLLM()

    monkeypatch.setattr("app.agent.nodes._build_gemini_llm", lambda *args, **kwargs: FakeLLM())

    out = fetch_jobs_node(
        {
            "role": "Data Analyst",
            "location": "Bangalore",
            "country_code": "in",
            "retry_count": 0,
            "search_plan": {
                "country_code": "in",
                "search_queries": [{"query": "Data Analyst", "location": "Bangalore", "country": "in", "max_pages": 1}],
            },
        }
    )

    assert len(out["postings"]) == 5
    assert len(out["search_queries"]) == 1
    assert "Data Analyst @ Bangalore" in out["search_queries"][0]

