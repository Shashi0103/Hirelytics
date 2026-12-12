"""FastAPI route definitions for Hirelytics."""

from typing import List

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.responses import JSONResponse

from app.api.models import (
    AnalysisResultResponse,
    AnalysisStartResponse,
    AnalysisStatusResponse,
    AnalysisSummaryItem,
    HealthResponse,
    ResumeAnalysisRequest,
    StartAnalysisRequest,
)
from app.api.session_manager import session_manager
from app.config import get_settings
from app.services.markdown_renderer import render_markdown_brief

router = APIRouter(prefix="/api", tags=["Hirelytics"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Report service health and external integration readiness."""
    cfg = get_settings()
    return HealthResponse(
        status="ok",
        gemini_configured=cfg.has_gemini_credentials,
        gemini_model=cfg.gemini_model,
        adzuna_configured=cfg.has_adzuna_credentials,
        adzuna_country=cfg.adzuna_country,
        details={
            "target_posting_count": cfg.target_posting_count,
            "max_search_retries": cfg.max_search_retries,
            "batch_size": cfg.batch_size,
        },
    )


@router.get("/analyses", response_model=List[AnalysisSummaryItem])
def list_analyses() -> List[AnalysisSummaryItem]:
    """List in-memory analysis sessions from the current server lifecycle."""
    return session_manager.list_sessions()


@router.post(
    "/analysis/start",
    response_model=AnalysisStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_analysis(request: StartAnalysisRequest) -> AnalysisStartResponse:
    """Start a new LangGraph Talent Market Research execution."""
    record = session_manager.start_analysis(request.model_dump())
    return AnalysisStartResponse(
        thread_id=record.thread_id,
        status=record.status,
        current_stage=record.current_stage,
        message="Analysis started.",
    )


@router.post("/analysis/resume", response_model=AnalysisStartResponse)
def resume_analysis(request: ResumeAnalysisRequest) -> AnalysisStartResponse:
    """Resume an interrupted execution on the exact same thread_id using Command(resume=...)."""
    try:
        record = session_manager.resume_analysis(
            thread_id=request.thread_id,
            answers=request.answers,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return AnalysisStartResponse(
        thread_id=record.thread_id,
        status=record.status,
        current_stage=record.current_stage,
        message="Analysis resumed on existing thread.",
    )


@router.get("/analysis/{thread_id}/status", response_model=AnalysisStatusResponse)
def get_analysis_status(thread_id: str) -> AnalysisStatusResponse:
    """Retrieve live execution stage and clarification prompts if interrupted."""
    try:
        return session_manager.get_status(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/analysis/{thread_id}/result", response_model=AnalysisResultResponse)
def get_analysis_result(thread_id: str) -> AnalysisResultResponse:
    """Retrieve the validated TalentMarketBrief once execution finishes."""
    try:
        status_info = session_manager.get_status(thread_id)
        brief = session_manager.get_result(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    return AnalysisResultResponse(
        thread_id=thread_id,
        status=status_info.status,
        brief=brief,
    )


@router.get("/analysis/{thread_id}/export/json")
def export_json(thread_id: str) -> Response:
    """Export the validated TalentMarketBrief as downloadable JSON."""
    try:
        brief = session_manager.get_result(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    return JSONResponse(
        content=brief.model_dump(),
        headers={
            "Content-Disposition": f'attachment; filename="hirelytics-brief-{thread_id}.json"'
        },
    )


@router.get("/analysis/{thread_id}/export/markdown")
def export_markdown(thread_id: str) -> Response:
    """Export the readable Markdown market intelligence brief."""
    try:
        brief = session_manager.get_result(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    md = brief.markdown_report or render_markdown_brief(brief)
    return Response(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="hirelytics-brief-{thread_id}.md"'
        },
    )
