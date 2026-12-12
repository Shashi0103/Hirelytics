"""FastAPI request and response schemas."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.agent.schemas import ClarificationQuestion, TalentMarketBrief


class StartAnalysisRequest(BaseModel):
    """Payload to start a new Hirelytics market intelligence run."""

    role: str = Field(..., min_length=1, max_length=150)
    location: str = Field(..., min_length=1, max_length=150)
    seniority: Optional[str] = Field(default=None, max_length=80)
    experience: Optional[str] = Field(default=None, max_length=80)
    work_mode: Optional[str] = Field(default=None, max_length=60)
    currency: Optional[str] = Field(default=None, max_length=10)
    additional_requirements: Optional[str] = Field(default=None, max_length=1000)
    target_postings: Optional[int] = Field(default=None, ge=5, le=500)


class ResumeAnalysisRequest(BaseModel):
    """Payload to resume an interrupted LangGraph execution via Command(resume=...)."""

    thread_id: str = Field(..., min_length=1)
    answers: Dict[str, str] = Field(..., min_length=1)


class AnalysisStatusResponse(BaseModel):
    """Real-time execution status of a LangGraph thread."""

    thread_id: str
    status: str  # running | awaiting_clarification | completed | completed_with_warnings | failed
    current_stage: str
    completed_stages: List[str] = Field(default_factory=list)
    clarification_needed: bool = False
    clarification_questions: List[ClarificationQuestion] = Field(default_factory=list)
    postings_retrieved: int = 0
    unique_postings: int = 0
    retry_count: int = 0
    error_messages: List[str] = Field(default_factory=list)
    role: str = ""
    location: str = ""
    created_at: str = ""
    updated_at: str = ""


class AnalysisStartResponse(BaseModel):
    """Response returned immediately when starting or resuming an analysis."""

    thread_id: str
    status: str
    current_stage: str
    message: str


class AnalysisSummaryItem(BaseModel):
    """Lightweight summary of a tracked analysis session for Dashboard & History."""

    thread_id: str
    role: str
    location: str
    currency: str
    status: str
    current_stage: str
    postings_analyzed: int = 0
    median_salary: Optional[float] = None
    hiring_outlook: Optional[str] = None
    created_at: str
    updated_at: str


class HealthResponse(BaseModel):
    """System health and configuration readiness (without exposing secrets)."""

    status: str
    app_name: str = "Hirelytics"
    gemini_configured: bool
    gemini_model: str
    adzuna_configured: bool
    adzuna_country: str
    checkpointer: str = "MemorySaver (in-memory; does not persist across server restarts)"
    details: Dict[str, Any] = Field(default_factory=dict)


class AnalysisResultResponse(BaseModel):
    """Completed analysis payload containing structured brief."""

    thread_id: str
    status: str
    brief: TalentMarketBrief
