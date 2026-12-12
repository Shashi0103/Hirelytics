"""Tests for Human-in-the-Loop interrupt(), Command(resume=...), and FastAPI thread flow."""

import time

from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from app.agent.graph import build_hirelytics_graph
from app.agent.schemas import TalentMarketBrief
from app.main import app


def test_ambiguous_request_interrupts_and_resumes_on_same_thread(monkeypatch):
    """'Engineer, Texas' triggers interrupt(), pauses, and resumes via Command(resume=...)."""
    from tests.conftest import make_mock_adzuna_results

    mock_postings = make_mock_adzuna_results(
        count=12, role="Software Engineer", location="Austin, Texas", currency="USD"
    )

    def fake_fetch(query, location, page=1, country="us", results_per_page=50, settings=None):
        return {"count": len(mock_postings), "results": mock_postings}

    monkeypatch.setattr("app.tools.jobs_search.fetch_adzuna_jobs_page", fake_fetch)

    graph = build_hirelytics_graph(checkpointer=MemorySaver())
    thread_id = "hitl-thread-123"
    config = {"configurable": {"thread_id": thread_id}}

    # Step 1: Start execution -> must pause at clarification_node via interrupt()
    paused = graph.invoke(
        {
            "thread_id": thread_id,
            "role": "Engineer",
            "location": "Texas",
            "target_postings": 10,
            "maximum_retries": 2,
        },
        config=config,
    )

    assert "__interrupt__" in paused
    interrupt_val = paused["__interrupt__"][0].value
    questions = interrupt_val["questions"]
    assert len(questions) >= 2
    q_fields = {q["field"] for q in questions}
    assert "role" in q_fields
    assert "location" in q_fields

    # Step 2: Resume exact same thread using Command(resume=...)
    answers = {"q_role": "Software Engineer", "q_location": "Austin, Texas"}
    resumed = graph.invoke(Command(resume=answers), config=config)

    assert "__interrupt__" not in resumed
    assert resumed["role"] == "Software Engineer"
    assert resumed["location"] == "Austin, Texas"
    assert resumed["clarification_completed"] is True
    assert resumed["validation_passed"] is True

    brief = TalentMarketBrief.model_validate(resumed["final_brief"])
    assert brief.hiring_request.role == "Software Engineer"
    assert brief.hiring_request.location == "Austin, Texas"
    assert brief.hiring_request.currency == "USD"
    assert len(brief.qa_history) == 2
    # Currency defaulted from location must be documented as an assumption
    assert any("Defaulted currency to USD" in a for a in brief.assumptions)


def test_vague_clarification_answer_handled_without_infinite_loop(monkeypatch):
    """Vague answers like 'Other' or 'anything' are recorded as assumptions and do not re-loop."""
    from tests.conftest import make_mock_adzuna_results

    mock_postings = make_mock_adzuna_results(count=10, role="Engineer", location="Texas", currency="USD")
    monkeypatch.setattr(
        "app.tools.jobs_search.fetch_adzuna_jobs_page",
        lambda *args, **kwargs: {"count": len(mock_postings), "results": mock_postings},
    )

    graph = build_hirelytics_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "vague-answer-thread"}}

    paused = graph.invoke(
        {"thread_id": "vague-answer-thread", "role": "Engineer", "location": "Texas", "target_postings": 10},
        config=config,
    )
    assert "__interrupt__" in paused

    resumed = graph.invoke(
        Command(resume={"q_role": "Other", "q_location": "anything"}),
        config=config,
    )
    assert "__interrupt__" not in resumed
    assert resumed["validation_passed"] is True
    assert any("non-specific answer" in a for a in resumed["assumptions"])


def test_fastapi_hitl_endpoints_end_to_end(monkeypatch):
    """Test /api/analysis/start -> /status -> /resume -> /result -> /export/json & markdown."""
    from tests.conftest import make_mock_adzuna_results

    mock_postings = make_mock_adzuna_results(
        count=11, role="Software Engineer", location="Austin, Texas", currency="USD"
    )
    monkeypatch.setattr(
        "app.tools.jobs_search.fetch_adzuna_jobs_page",
        lambda *args, **kwargs: {"count": len(mock_postings), "results": mock_postings},
    )

    client = TestClient(app)

    # Start ambiguous request
    resp = client.post("/api/analysis/start", json={"role": "Engineer", "location": "Texas"})
    assert resp.status_code == 202
    thread_id = resp.json()["thread_id"]

    # Poll until awaiting_clarification
    status_data = None
    for _ in range(40):
        st = client.get(f"/api/analysis/{thread_id}/status")
        assert st.status_code == 200
        status_data = st.json()
        if status_data["status"] == "awaiting_clarification":
            break
        time.sleep(0.05)

    assert status_data is not None
    assert status_data["status"] == "awaiting_clarification"
    assert len(status_data["clarification_questions"]) >= 2

    # Resume same thread
    res_resp = client.post(
        "/api/analysis/resume",
        json={
            "thread_id": thread_id,
            "answers": {"q_role": "Software Engineer", "q_location": "Austin, Texas"},
        },
    )
    assert res_resp.status_code == 200
    assert res_resp.json()["thread_id"] == thread_id

    # Poll until completed
    final_status = None
    for _ in range(60):
        st = client.get(f"/api/analysis/{thread_id}/status")
        final_status = st.json()
        if final_status["status"] in {"completed", "completed_with_warnings", "failed"}:
            break
        time.sleep(0.05)

    assert final_status is not None
    assert final_status["status"] in {"completed", "completed_with_warnings"}

    result_resp = client.get(f"/api/analysis/{thread_id}/result")
    assert result_resp.status_code == 200
    brief = TalentMarketBrief.model_validate(result_resp.json()["brief"])
    assert brief.hiring_request.role == "Software Engineer"

    json_export = client.get(f"/api/analysis/{thread_id}/export/json")
    assert json_export.status_code == 200
    assert json_export.json()["hiring_request"]["location"] == "Austin, Texas"

    md_export = client.get(f"/api/analysis/{thread_id}/export/markdown")
    assert md_export.status_code == 200
    assert "Software Engineer" in md_export.text
