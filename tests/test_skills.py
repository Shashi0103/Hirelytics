"""Tests for skill alias normalization, single-count per posting, and >200 batch processing."""

from langgraph.checkpoint.memory import MemorySaver

from app.agent.graph import build_hirelytics_graph
from app.agent.schemas import TalentMarketBrief
from app.services.skill_analyzer import (
    aggregate_skill_counts,
    extract_skills_per_posting,
    normalize_skill_name,
)


def test_skill_alias_normalization():
    assert normalize_skill_name("Postgres") == "PostgreSQL"
    assert normalize_skill_name("postgresql") == "PostgreSQL"
    assert normalize_skill_name("Amazon Web Services") == "AWS"
    assert normalize_skill_name("JS") == "JavaScript"
    assert normalize_skill_name("Node") == "Node.js"
    assert normalize_skill_name("k8s") == "Kubernetes"


def test_skill_counted_only_once_per_unique_posting():
    postings = [
        {
            "id": "p1",
            "title": "Python & Postgres Developer",
            "description": "Must know Python, python scripting, Postgres, PostgreSQL, JS, and Node.",
        },
        {
            "id": "p2",
            "title": "Backend Engineer",
            "description": "Experience with Amazon Web Services, AWS Lambda, and Python.",
        },
    ]

    posting_skills, _, _ = extract_skills_per_posting(postings, llm=None)
    aggregated = aggregate_skill_counts(posting_skills, total_unique_postings=2)
    by_name = {s.skill: s for s in aggregated}

    # Python appeared multiple times in p1 and once in p2 -> total count must be 2 (100%)
    assert by_name["Python"].posting_count == 2
    assert by_name["Python"].percentage == 100.0
    # Postgres + PostgreSQL in p1 -> counted once for p1 (50%)
    assert by_name["PostgreSQL"].posting_count == 1
    assert by_name["PostgreSQL"].percentage == 50.0
    # Amazon Web Services + AWS in p2 -> counted once for p2 (50%)
    assert by_name["AWS"].posting_count == 1


def test_batch_processing_above_200_postings_via_langgraph_send(monkeypatch):
    """Verify >200 unique postings route through batch_analysis_node (Send) -> merge_analysis_node."""
    raw_250 = []
    for i in range(1, 251):
        # Salaries from 101,000 to 350,000 -> exact median is 225,500
        sal = 100000 + i * 1000
        raw_250.append(
            {
                "id": f"bulk-{i}",
                "title": f"Software Engineer {i}",
                "company": {"display_name": f"Employer {(i % 20) + 1}"},
                "location": {"display_name": "Austin, Texas"},
                "description": "Python, SQL, Docker, and AWS required.",
                "salary_min": sal,
                "salary_max": sal,
                "currency": "USD",
                "created": "2026-12-11T08:00:00Z",
                "redirect_url": f"https://jobs.example.com/bulk/{i}",
            }
        )

    monkeypatch.setattr(
        "app.tools.jobs_search.fetch_adzuna_jobs_page",
        lambda *args, **kwargs: {"count": 250, "results": raw_250},
    )

    graph = build_hirelytics_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "bulk-250-thread"}}

    result = graph.invoke(
        {
            "thread_id": "bulk-250-thread",
            "role": "Software Engineer",
            "location": "Austin, Texas",
            "currency": "USD",
            "target_postings": 200,
        },
        config=config,
    )

    assert result["validation_passed"] is True
    assert len(result["batch_chunks"]) == 2
    assert len(result["batch_results"]) == 2

    brief = TalentMarketBrief.model_validate(result["final_brief"])
    assert brief.postings_analyzed == 250
    assert brief.run_notes.batch_processing_used is True
    assert brief.run_notes.batch_count == 2
    # Exact pooled median of [101000..350000] = 225500 (proves no naive batch median averaging!)
    assert brief.compensation_analysis.median_salary == 225500.0
    # Skills must not be double counted across batches
    skill_map = {s.skill: s.posting_count for s in brief.skills}
    assert skill_map["Python"] == 250
