"""Thread-safe execution manager driving LangGraph stream/resume with MemorySaver."""

import logging
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from langgraph.types import Command

from app.agent.graph import hirelytics_graph
from app.agent.schemas import ClarificationQuestion, TalentMarketBrief
from app.api.models import AnalysisStatusResponse, AnalysisSummaryItem
from app.config import get_settings

logger = logging.getLogger(__name__)

_NODE_TO_STAGES: Dict[str, List[str]] = {
    "intake_node": ["Understanding request", "Checking request clarity"],
    "clarification_node": ["Clarification received"],
    "search_planning_node": ["Planning searches"],
    "fetch_jobs_node": ["Retrieving jobs"],
    "sufficiency_check_node": ["Removing duplicates"],
    "analysis_node": ["Analyzing salaries", "Extracting skills", "Evaluating hiring difficulty"],
    "batch_analysis_node": ["Analyzing salaries", "Extracting skills"],
    "merge_analysis_node": ["Evaluating hiring difficulty"],
    "brief_generation_node": ["Generating report"],
    "validation_node": ["Completed"],
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class SessionRecord:
    """In-memory metadata snapshot for an active or completed LangGraph thread."""

    def __init__(self, thread_id: str, role: str, location: str, currency: str):
        now = _now_iso()
        self.thread_id = thread_id
        self.role = role
        self.location = location
        self.currency = currency
        self.status = "running"
        self.current_stage = "Understanding request"
        self.completed_stages: List[str] = []
        self.clarification_needed = False
        self.clarification_questions: List[Dict[str, Any]] = []
        self.postings_retrieved = 0
        self.unique_postings = 0
        self.retry_count = 0
        self.error_messages: List[str] = []
        self.final_brief: Optional[Dict[str, Any]] = None
        self.markdown_report: str = ""
        self.created_at = now
        self.updated_at = now


class AnalysisSessionManager:
    """Coordinates background LangGraph runs and HITL resumptions on the same thread_id."""

    def __init__(self, graph=None):
        self._graph = graph or hirelytics_graph
        self._sessions: Dict[str, SessionRecord] = {}
        self._lock = threading.RLock()

    def start_analysis(self, payload: Dict[str, Any]) -> SessionRecord:
        cfg = get_settings()
        thread_id = str(uuid.uuid4())
        role = str(payload.get("role") or "").strip()
        location = str(payload.get("location") or "").strip()
        currency = str(payload.get("currency") or "").strip().upper()

        record = SessionRecord(
            thread_id=thread_id,
            role=role,
            location=location,
            currency=currency or "USD",
        )
        with self._lock:
            self._sessions[thread_id] = record

        initial_state: Dict[str, Any] = {
            "thread_id": thread_id,
            "role": role,
            "location": location,
            "seniority": payload.get("seniority"),
            "experience": payload.get("experience"),
            "work_mode": payload.get("work_mode"),
            "currency": currency,
            "additional_requirements": payload.get("additional_requirements"),
            "target_postings": int(payload.get("target_postings") or cfg.target_posting_count),
            "maximum_retries": cfg.max_search_retries,
        }

        worker = threading.Thread(
            target=self._run_graph,
            args=(thread_id, initial_state),
            daemon=True,
            name=f"hirelytics-{thread_id[:8]}",
        )
        worker.start()
        return record

    def resume_analysis(self, thread_id: str, answers: Dict[str, str]) -> SessionRecord:
        with self._lock:
            record = self._sessions.get(thread_id)
            if record is None:
                raise KeyError(f"Unknown thread_id '{thread_id}'.")
            if record.status != "awaiting_clarification":
                raise ValueError(
                    f"Thread '{thread_id}' is in status '{record.status}' and cannot be resumed."
                )
            record.status = "running"
            record.clarification_needed = False
            record.current_stage = "Planning searches"
            record.updated_at = _now_iso()

        worker = threading.Thread(
            target=self._run_graph,
            args=(thread_id, Command(resume=answers)),
            daemon=True,
            name=f"hirelytics-resume-{thread_id[:8]}",
        )
        worker.start()
        return record

    def _run_graph(self, thread_id: str, graph_input: Any) -> None:
        config = {"configurable": {"thread_id": thread_id}}
        try:
            for update in self._graph.stream(graph_input, config=config, stream_mode="updates"):
                if not isinstance(update, dict):
                    continue

                with self._lock:
                    record = self._sessions.get(thread_id)
                    if record is None:
                        continue

                    if "__interrupt__" in update:
                        interrupts = update["__interrupt__"]
                        payload = {}
                        if interrupts and hasattr(interrupts[0], "value"):
                            payload = interrupts[0].value or {}
                        elif isinstance(interrupts, (list, tuple)) and interrupts and isinstance(interrupts[0], dict):
                            payload = interrupts[0]
                        record.status = "awaiting_clarification"
                        record.clarification_needed = True
                        record.clarification_questions = list(payload.get("questions") or [])
                        record.current_stage = "Checking request clarity"
                        record.updated_at = _now_iso()
                        continue

                    for node_name, node_state in update.items():
                        if not isinstance(node_state, dict):
                            continue
                        for stage in _NODE_TO_STAGES.get(node_name, []):
                            if stage not in record.completed_stages:
                                record.completed_stages.append(stage)
                        if node_state.get("current_stage"):
                            record.current_stage = str(node_state["current_stage"])
                        if node_state.get("role"):
                            record.role = str(node_state["role"])
                        if node_state.get("location"):
                            record.location = str(node_state["location"])
                        if node_state.get("currency"):
                            record.currency = str(node_state["currency"])
                        if "postings" in node_state:
                            record.postings_retrieved = len(node_state.get("postings") or [])
                        if "unique_postings" in node_state:
                            record.unique_postings = len(node_state.get("unique_postings") or [])
                        if "retry_count" in node_state:
                            record.retry_count = int(node_state.get("retry_count") or 0)
                        if "error_messages" in node_state:
                            record.error_messages = list(node_state.get("error_messages") or [])
                        if node_state.get("final_brief"):
                            record.final_brief = node_state["final_brief"]
                        if node_state.get("markdown_report"):
                            record.markdown_report = str(node_state["markdown_report"])
                        if node_state.get("execution_status"):
                            record.status = str(node_state["execution_status"])
                        record.updated_at = _now_iso()

            # Inspect final snapshot to ensure consistent terminal/interrupt status
            snapshot = self._graph.get_state(config)
            values = getattr(snapshot, "values", {}) or {}
            tasks = getattr(snapshot, "tasks", ()) or ()
            has_interrupt = any(getattr(t, "interrupts", None) for t in tasks)

            with self._lock:
                record = self._sessions.get(thread_id)
                if record is None:
                    return
                if has_interrupt:
                    record.status = "awaiting_clarification"
                    record.clarification_needed = True
                    for t in tasks:
                        ints = getattr(t, "interrupts", None) or []
                        if ints and hasattr(ints[0], "value") and isinstance(ints[0].value, dict):
                            record.clarification_questions = list(ints[0].value.get("questions") or [])
                            break
                else:
                    if values.get("final_brief"):
                        record.final_brief = values["final_brief"]
                    if values.get("markdown_report"):
                        record.markdown_report = values["markdown_report"]
                    if values.get("execution_status"):
                        record.status = str(values["execution_status"])
                    elif record.final_brief:
                        record.status = "completed"
                record.updated_at = _now_iso()

        except Exception as exc:
            logger.exception("LangGraph execution failed for thread %s: %s", thread_id, exc)
            with self._lock:
                record = self._sessions.get(thread_id)
                if record is not None:
                    record.status = "failed"
                    record.current_stage = "Failed"
                    record.error_messages.append(str(exc))
                    record.updated_at = _now_iso()

    def get_status(self, thread_id: str) -> AnalysisStatusResponse:
        with self._lock:
            record = self._sessions.get(thread_id)
            if record is None:
                raise KeyError(f"Unknown thread_id '{thread_id}'.")
            return AnalysisStatusResponse(
                thread_id=record.thread_id,
                status=record.status,
                current_stage=record.current_stage,
                completed_stages=list(record.completed_stages),
                clarification_needed=record.clarification_needed,
                clarification_questions=[
                    ClarificationQuestion(**q) for q in record.clarification_questions
                ],
                postings_retrieved=record.postings_retrieved,
                unique_postings=record.unique_postings,
                retry_count=record.retry_count,
                error_messages=list(record.error_messages),
                role=record.role,
                location=record.location,
                created_at=record.created_at,
                updated_at=record.updated_at,
            )

    def get_result(self, thread_id: str) -> TalentMarketBrief:
        with self._lock:
            record = self._sessions.get(thread_id)
            if record is None:
                raise KeyError(f"Unknown thread_id '{thread_id}'.")
            if record.status in {"running", "awaiting_clarification"}:
                raise ValueError(f"Analysis '{thread_id}' is not completed yet (status={record.status}).")
            if not record.final_brief:
                raise RuntimeError(
                    f"Analysis '{thread_id}' failed to produce a valid brief: {'; '.join(record.error_messages)}"
                )
            return TalentMarketBrief.model_validate(record.final_brief)

    def list_sessions(self) -> List[AnalysisSummaryItem]:
        with self._lock:
            items: List[AnalysisSummaryItem] = []
            for rec in sorted(self._sessions.values(), key=lambda r: r.created_at, reverse=True):
                brief = rec.final_brief or {}
                comp = brief.get("compensation_analysis") or {}
                outlook = brief.get("hiring_outlook") or {}
                items.append(
                    AnalysisSummaryItem(
                        thread_id=rec.thread_id,
                        role=rec.role,
                        location=rec.location,
                        currency=rec.currency,
                        status=rec.status,
                        current_stage=rec.current_stage,
                        postings_analyzed=int(brief.get("postings_analyzed") or rec.unique_postings or 0),
                        median_salary=comp.get("median_salary"),
                        hiring_outlook=outlook.get("category"),
                        created_at=rec.created_at,
                        updated_at=rec.updated_at,
                    )
                )
            return items


session_manager = AnalysisSessionManager()
