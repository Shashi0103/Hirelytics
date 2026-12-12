"""Execute the two required Hirelytics sample runs against the real LangGraph workflow.

When GEMINI_API_KEY and ADZUNA_APP_ID/ADZUNA_APP_KEY are configured in .env,
this script fetches live Adzuna postings and uses Gemini for planning, tool calling,
skill extraction, and narrative synthesis.

When credentials are missing, the graph still runs end-to-end (including HITL
interrupt/resume) without fabricating any postings, and transparently documents
the missing credential setup in run_notes.json, brief.json, and brief.md.
"""

import json
import sys
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.agent.graph import build_hirelytics_graph  # noqa: E402
from app.config import get_settings  # noqa: E402


def _write_sample_outputs(out_dir: Path, final_state: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    brief = final_state.get("final_brief") or {}
    md = final_state.get("markdown_report") or brief.get("markdown_report") or ""
    run_notes = final_state.get("run_notes") or brief.get("run_notes") or {}

    (out_dir / "brief.json").write_text(json.dumps(brief, indent=2), encoding="utf-8")
    (out_dir / "brief.md").write_text(md, encoding="utf-8")
    (out_dir / "run_notes.json").write_text(json.dumps(run_notes, indent=2), encoding="utf-8")


def run_clear_sample() -> None:
    graph = build_hirelytics_graph(checkpointer=MemorySaver())
    thread_id = "sample-clear-request"
    config = {"configurable": {"thread_id": thread_id}}

    final_state = graph.invoke(
        {
            "thread_id": thread_id,
            "role": "Data Analyst",
            "location": "Bangalore",
            "seniority": "Mid-level",
            "currency": "INR",
        },
        config=config,
    )
    out_dir = _REPO_ROOT / "samples" / "clear_request"
    _write_sample_outputs(out_dir, final_state)
    print(f"[clear_request] Wrote sample outputs to {out_dir} (postings={len(final_state.get('unique_postings') or [])})")


def run_ambiguous_sample() -> None:
    graph = build_hirelytics_graph(checkpointer=MemorySaver())
    thread_id = "sample-ambiguous-request"
    config = {"configurable": {"thread_id": thread_id}}

    paused_state = graph.invoke(
        {
            "thread_id": thread_id,
            "role": "Engineer",
            "location": "Texas",
        },
        config=config,
    )

    if "__interrupt__" not in paused_state:
        raise RuntimeError("Expected ambiguous sample ('Engineer, Texas') to trigger interrupt().")

    interrupt_payload = paused_state["__interrupt__"][0].value
    questions = interrupt_payload.get("questions") or []
    print(f"[ambiguous_request] Interrupted with {len(questions)} clarification question(s).")

    answers = {}
    for q in questions:
        if q.get("field") == "role":
            answers[q["id"]] = "Software Engineer"
        elif q.get("field") == "location":
            answers[q["id"]] = "Austin, Texas"

    resumed_state = graph.invoke(Command(resume=answers), config=config)
    out_dir = _REPO_ROOT / "samples" / "ambiguous_request"
    _write_sample_outputs(out_dir, resumed_state)
    print(
        f"[ambiguous_request] Resumed and wrote sample outputs to {out_dir} "
        f"(postings={len(resumed_state.get('unique_postings') or [])})"
    )


if __name__ == "__main__":
    cfg = get_settings()
    print(
        f"Credentials status -> Gemini: {cfg.has_gemini_credentials}, Adzuna: {cfg.has_adzuna_credentials}"
    )
    run_clear_sample()
    run_ambiguous_sample()
