"""Pydantic v2 structured output models for Hirelytics."""

from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


ConfidenceLevel = Literal["High", "Medium", "Low"]
OutlookCategory = Literal["Favourable", "Competitive", "Hard to fill"]
SalaryPeriod = Literal["annual", "monthly", "weekly", "daily", "hourly", "unknown"]


class ClarificationQuestion(BaseModel):
    """Structured human-in-the-loop clarification question."""

    id: str = Field(..., description="Unique question identifier, e.g. 'q_role'")
    field: Literal[
        "role",
        "location",
        "seniority",
        "experience",
        "work_mode",
        "currency",
        "additional_requirements",
    ] = Field(..., description="Target request field this question clarifies")
    question: str = Field(..., min_length=5, description="Question presented to the user")
    input_type: Literal["radio", "text"] = Field(
        default="radio",
        description="UI control type for collecting the user's answer",
    )
    options: List[str] = Field(
        default_factory=list,
        description="Suggested options for radio inputs (include 'Other' when appropriate)",
    )
    required: bool = Field(default=True)


class ClarityAssessment(BaseModel):
    """Structured LLM output deciding whether a hiring request needs clarification."""

    clarification_needed: bool = Field(
        ...,
        description="True if role or location is ambiguous/too broad/missing critical specificity",
    )
    reason: str = Field(..., description="Brief explanation of the clarity assessment")
    questions: List[ClarificationQuestion] = Field(
        default_factory=list,
        max_length=3,
        description="1 to 3 targeted clarification questions when clarification_needed is True",
    )
    normalized_role: Optional[str] = Field(
        default=None,
        description="Normalized or extracted role title if unambiguous",
    )
    normalized_location: Optional[str] = Field(
        default=None,
        description="Normalized or extracted location if unambiguous",
    )
    assumptions: List[str] = Field(
        default_factory=list,
        description="Any non-intrusive assumptions recorded during intake",
    )


class JobPosting(BaseModel):
    """Normalized job posting schema produced from Adzuna or other job sources."""

    id: str = Field(..., description="Unique job identifier from API or deterministic hash")
    title: str = Field(..., min_length=1)
    company: str = Field(default="Undisclosed Employer")
    location: str = Field(default="Undisclosed Location")
    description: str = Field(default="")
    salary_min: Optional[float] = Field(default=None, ge=0)
    salary_max: Optional[float] = Field(default=None, ge=0)
    currency: Optional[str] = Field(default=None)
    period: SalaryPeriod = Field(default="annual")
    posted_date: Optional[str] = Field(default=None, description="ISO date YYYY-MM-DD")
    source_url: Optional[str] = Field(default=None)
    source: str = Field(default="Adzuna")
    raw_salary_is_predicted: Optional[bool] = Field(default=None)

    @field_validator("salary_max")
    @classmethod
    def ensure_salary_order(cls, v: Optional[float], info) -> Optional[float]:
        s_min = info.data.get("salary_min")
        if v is not None and s_min is not None and v < s_min:
            return s_min
        return v


class SearchQuerySpec(BaseModel):
    """Individual search query specification."""

    query: str = Field(..., min_length=1)
    location: str = Field(..., min_length=1)
    country: str = Field(default="us")
    max_pages: int = Field(default=2, ge=1, le=5)


class SearchPlan(BaseModel):
    """Structured search plan produced by Gemini for querying the jobs API."""

    primary_role: str = Field(..., min_length=1)
    title_variants: List[str] = Field(default_factory=list, min_length=1, max_length=6)
    target_locations: List[str] = Field(default_factory=list, min_length=1, max_length=4)
    country_code: str = Field(default="us", min_length=2, max_length=2)
    search_queries: List[SearchQuerySpec] = Field(default_factory=list, min_length=1)
    broadening_strategy: str = Field(
        default="Expand title variants and widen geographic scope if posting count is low."
    )
    rationale: str = Field(default="")


class EmployerCount(BaseModel):
    """Employer posting volume entry."""

    company: str
    posting_count: int = Field(..., ge=1)
    share_pct: float = Field(..., ge=0.0, le=100.0)


class RecencyBucket(BaseModel):
    """Posting recency distribution bucket."""

    label: str
    count: int = Field(..., ge=0)


class DemandAnalysis(BaseModel):
    """Demand and posting volume metrics."""

    total_unique_postings: int = Field(..., ge=0)
    posted_last_7_days: int = Field(..., ge=0)
    posted_last_30_days: int = Field(..., ge=0)
    top_employers: List[EmployerCount] = Field(default_factory=list)
    recency_distribution: List[RecencyBucket] = Field(default_factory=list)
    volume_note: str = Field(
        default=(
            "Job posting counts reflect active advertisements retrieved during this run "
            "and serve as a proxy for demand rather than exact hiring headcount."
        )
    )


class CompensationAnalysis(BaseModel):
    """Deterministic compensation statistics computed via NumPy/Pandas."""

    currency: str = Field(default="USD")
    period: str = Field(default="annual")
    minimum_salary: Optional[float] = Field(default=None, ge=0)
    maximum_salary: Optional[float] = Field(default=None, ge=0)
    median_salary: Optional[float] = Field(default=None, ge=0)
    q1_salary: Optional[float] = Field(default=None, ge=0)
    q3_salary: Optional[float] = Field(default=None, ge=0)
    middle_50_low: Optional[float] = Field(default=None, ge=0)
    middle_50_high: Optional[float] = Field(default=None, ge=0)
    salary_disclosing_postings: int = Field(default=0, ge=0)
    total_postings: int = Field(default=0, ge=0)
    salary_disclosure_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    excluded_non_comparable_count: int = Field(default=0, ge=0)
    normalization_notes: List[str] = Field(default_factory=list)


class SkillInsight(BaseModel):
    """Aggregated skill demand metric."""

    skill: str
    posting_count: int = Field(..., ge=1)
    percentage: float = Field(..., ge=0.0, le=100.0)
    confidence: ConfidenceLevel


class MarketInsight(BaseModel):
    """Evidence-backed market insight with explicit confidence and citations."""

    title: str
    description: str
    confidence: ConfidenceLevel
    supporting_postings_count: int = Field(..., ge=0)
    supporting_evidence: str
    source_references: List[str] = Field(default_factory=list)


class Recommendation(BaseModel):
    """Actionable recruiting recommendations derived from market evidence."""

    suggested_job_title: str
    suggested_salary_band: str
    top_skills_to_prioritize: List[str] = Field(default_factory=list)
    sourcing_strategy: str = Field(default="")
    rationale: str = Field(default="")


class HiringOutlook(BaseModel):
    """Overall market difficulty assessment."""

    category: OutlookCategory
    one_line_reason: str
    confidence: ConfidenceLevel
    proxy_disclaimer: str = Field(
        default=(
            "Job-posting volume is only a proxy for market demand and does not directly "
            "measure the supply of available qualified candidates."
        )
    )


class QARecord(BaseModel):
    """Record of a clarification question asked and the user's answer."""

    question_id: str
    field: str
    question: str
    answer: str


class RunNotes(BaseModel):
    """Operational trace of the agent execution."""

    thread_id: str
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )
    questions_asked: List[ClarificationQuestion] = Field(default_factory=list)
    answers_received: Dict[str, str] = Field(default_factory=dict)
    qa_history: List[QARecord] = Field(default_factory=list)
    search_queries_executed: List[str] = Field(default_factory=list)
    raw_postings_retrieved: int = Field(default=0, ge=0)
    unique_postings_analyzed: int = Field(default=0, ge=0)
    retry_count: int = Field(default=0, ge=0, le=2)
    batch_processing_used: bool = Field(default=False)
    batch_count: int = Field(default=0, ge=0)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)


class HiringRequestSummary(BaseModel):
    """Normalized summary of the hiring request."""

    role: str
    location: str
    seniority: Optional[str] = None
    experience: Optional[str] = None
    work_mode: Optional[str] = None
    currency: str = "USD"
    additional_requirements: Optional[str] = None


class PostingSkillExtraction(BaseModel):
    """Skills extracted for a single posting by Gemini."""

    posting_id: str
    skills: List[str] = Field(default_factory=list)


class BatchSkillExtractionOutput(BaseModel):
    """Structured Gemini output for extracting skills across multiple postings."""

    extractions: List[PostingSkillExtraction] = Field(default_factory=list)


class BriefNarrativeOutput(BaseModel):
    """Structured Gemini output for narrative synthesis grounded in Python stats."""

    executive_summary: str = Field(
        ...,
        description="Concise 2-3 sentence executive summary grounded strictly in computed metrics",
    )
    market_insights: List[MarketInsight] = Field(default_factory=list, min_length=2, max_length=6)
    recommendations: Recommendation
    hiring_outlook: HiringOutlook
    additional_limitations: List[str] = Field(default_factory=list)


class TalentMarketBrief(BaseModel):
    """Complete client-ready Talent Market Intelligence Brief."""

    hiring_request: HiringRequestSummary
    executive_summary: str
    demand_analysis: DemandAnalysis
    compensation_analysis: CompensationAnalysis
    skills: List[SkillInsight] = Field(default_factory=list)
    top_employers: List[EmployerCount] = Field(default_factory=list)
    market_insights: List[MarketInsight] = Field(default_factory=list)
    recommendations: Recommendation
    hiring_outlook: HiringOutlook
    run_notes: RunNotes
    qa_history: List[QARecord] = Field(default_factory=list)
    postings_analyzed: int = Field(..., ge=0)
    assumptions: List[str] = Field(default_factory=list)
    data_sources: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    source_postings: List[JobPosting] = Field(default_factory=list)
    markdown_report: str = Field(default="")
