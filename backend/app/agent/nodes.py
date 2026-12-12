"""LangGraph node implementations for the Hirelytics Talent Market Research Agent."""

import logging
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langgraph.types import interrupt

from app.agent.prompts import (
    BRIEF_SYNTHESIS_SYSTEM_PROMPT,
    CLARITY_SYSTEM_PROMPT,
    SEARCH_PLANNING_SYSTEM_PROMPT,
    TOOL_CALLING_SEARCH_SYSTEM_PROMPT,
)
from app.agent.schemas import (
    BriefNarrativeOutput,
    ClarificationQuestion,
    ClarityAssessment,
    ConfidenceLevel,
    HiringOutlook,
    HiringRequestSummary,
    JobPosting,
    MarketInsight,
    QARecord,
    Recommendation,
    RunNotes,
    SearchPlan,
    SearchQuerySpec,
    TalentMarketBrief,
)
from app.agent.state import BatchWorkerState, HirelyticsState
from app.config import Settings, get_settings
from app.services.batch_processor import (
    analyze_single_batch,
    merge_batch_results,
    split_into_batches,
)
from app.services.deduplication import deduplicate_postings
from app.services.markdown_renderer import render_markdown_brief
from app.services.market_analyzer import (
    analyze_demand,
    compute_deterministic_hiring_outlook,
    compute_overall_confidence,
    count_distinct_named_employers,
)
from app.services.salary_analyzer import analyze_compensation
from app.services.skill_analyzer import aggregate_skill_counts, extract_skills_per_posting
from app.tools.jobs_search import search_jobs
from app.utils.validators import (
    infer_country_and_currency,
    is_location_ambiguous,
    is_role_ambiguous,
)

logger = logging.getLogger(__name__)


def _build_gemini_llm(cfg: Optional[Settings] = None, temperature: float = 0.1) -> Optional[Any]:
    settings = cfg or get_settings()
    if not settings.has_gemini_credentials:
        return None
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=temperature,
    )


def _append_stage(state: HirelyticsState, stage: str) -> List[str]:
    history = list(state.get("stage_history") or [])
    if not history or history[-1] != stage:
        history.append(stage)
    return history


def _default_questions_for_ambiguity(role: str, location: str) -> List[ClarificationQuestion]:
    questions: List[ClarificationQuestion] = []
    if is_role_ambiguous(role):
        role_low = (role or "").strip().lower()
        if "engineer" in role_low:
            options = [
                "Software Engineer",
                "Civil Engineer",
                "Mechanical Engineer",
                "Electrical Engineer",
                "Data Engineer",
                "Other",
            ]
        elif "analyst" in role_low:
            options = ["Data Analyst", "Business Analyst", "Financial Analyst", "Systems Analyst", "Other"]
        elif "developer" in role_low:
            options = ["Full Stack Developer", "Backend Developer", "Frontend Developer", "Mobile Developer", "Other"]
        else:
            options = ["Software Engineer", "Data Analyst", "Product Manager", "Other"]

        questions.append(
            ClarificationQuestion(
                id="q_role",
                field="role",
                question=f"What specific type of {role or 'role'} are you hiring for?",
                input_type="radio",
                options=options,
                required=True,
            )
        )

    if is_location_ambiguous(location):
        loc_low = (location or "").strip().lower()
        if "texas" in loc_low:
            loc_options = ["Austin, Texas", "Dallas, Texas", "Houston, Texas", "Entire Texas", "Other"]
        elif "california" in loc_low:
            loc_options = ["San Francisco, California", "Los Angeles, California", "San Diego, California", "Entire California", "Other"]
        elif "india" in loc_low:
            loc_options = ["Bangalore, India", "Hyderabad, India", "Mumbai, India", "Delhi NCR, India", "Entire India"]
        else:
            loc_options = [f"Major metro in {location}", f"Entire {location}", "Remote"]

        questions.append(
            ClarificationQuestion(
                id="q_location",
                field="location",
                question=f"Which specific location within '{location}' should be researched?",
                input_type="radio",
                options=loc_options,
                required=True,
            )
        )

    return questions


def intake_node(state: HirelyticsState) -> Dict[str, Any]:
    """Node 1: Normalize initial request and assess clarity via Gemini + deterministic guards."""
    cfg = get_settings()
    role = (state.get("role") or "").strip()
    location = (state.get("location") or "").strip()
    seniority = (state.get("seniority") or "").strip() or None
    experience = (state.get("experience") or "").strip() or None
    work_mode = (state.get("work_mode") or "").strip() or None
    explicit_currency = (state.get("currency") or "").strip() or None
    additional_req = (state.get("additional_requirements") or "").strip() or None

    country_code, resolved_currency, curr_assumption = infer_country_and_currency(
        location=location,
        explicit_currency=explicit_currency,
        default_country=cfg.adzuna_country,
    )

    assumptions = list(state.get("assumptions") or [])
    if curr_assumption and curr_assumption not in assumptions:
        assumptions.append(curr_assumption)

    errors = list(state.get("error_messages") or [])
    clarification_needed = False
    questions: List[ClarificationQuestion] = []

    det_role_amb = is_role_ambiguous(role)
    det_loc_amb = is_location_ambiguous(location)

    llm = _build_gemini_llm(cfg, temperature=0.0)
    if llm is not None:
        try:
            structured_llm = llm.with_structured_output(ClarityAssessment)
            user_prompt = (
                f"Hiring Request:\n"
                f"- Role: {role or '(missing)'}\n"
                f"- Location: {location or '(missing)'}\n"
                f"- Seniority: {seniority or 'Not specified'}\n"
                f"- Experience: {experience or 'Not specified'}\n"
                f"- Work mode: {work_mode or 'Not specified'}\n"
                f"- Currency: {explicit_currency or 'Not specified'}\n"
                f"- Additional requirements: {additional_req or 'None'}\n"
            )
            assessment = structured_llm.invoke(
                [
                    SystemMessage(content=CLARITY_SYSTEM_PROMPT),
                    HumanMessage(content=user_prompt),
                ]
            )
            if isinstance(assessment, ClarityAssessment):
                clarification_needed = assessment.clarification_needed
                questions = list(assessment.questions or [])
                if assessment.normalized_role and not det_role_amb:
                    role = assessment.normalized_role.strip()
                if assessment.normalized_location and not det_loc_amb:
                    location = assessment.normalized_location.strip()
                for a in assessment.assumptions:
                    if a and a not in assumptions:
                        assumptions.append(a)
        except Exception as exc:
            logger.warning("Gemini intake clarity check failed; using deterministic rules: %s", exc)
            errors.append(f"Gemini clarity check fallback triggered: {exc}")

    # Enforce deterministic guardrails for clearly ambiguous inputs (e.g. "Engineer, Texas")
    if det_role_amb or det_loc_amb:
        clarification_needed = True
        fallback_qs = _default_questions_for_ambiguity(role, location)
        existing_fields = {q.field for q in questions}
        for fq in fallback_qs:
            if fq.field not in existing_fields:
                questions.append(fq)
        questions = questions[:3]

    # Ensure if clarification_needed is True we always have at least 1 question
    if clarification_needed and not questions:
        questions = _default_questions_for_ambiguity(role, location)
        if not questions:
            clarification_needed = False

    return {
        "role": role,
        "location": location,
        "seniority": seniority,
        "experience": experience,
        "work_mode": work_mode,
        "currency": resolved_currency,
        "country_code": country_code,
        "additional_requirements": additional_req,
        "clarification_needed": clarification_needed,
        "clarification_completed": not clarification_needed,
        "clarification_questions": [q.model_dump() for q in questions],
        "maximum_retries": min(2, int(state.get("maximum_retries") or cfg.max_search_retries)),
        "target_postings": int(state.get("target_postings") or cfg.target_posting_count),
        "retry_count": 0,
        "postings": [],
        "unique_postings": [],
        "assumptions": assumptions,
        "error_messages": errors,
        "execution_status": "awaiting_clarification" if clarification_needed else "running",
        "current_stage": "Checking request clarity",
        "stage_history": _append_stage(state, "Checking request clarity"),
    }


def clarification_node(state: HirelyticsState) -> Dict[str, Any]:
    """Node 2: Pause execution with interrupt() and apply user answers on Command(resume=...)."""
    questions = state.get("clarification_questions") or []
    interrupt_payload = {
        "thread_id": state.get("thread_id"),
        "message": "Additional details are needed to accurately benchmark this talent market.",
        "questions": questions,
    }

    # Pauses execution here; returns resume value when resumed with Command(resume=...)
    raw_answers = interrupt(interrupt_payload)

    answers: Dict[str, str] = {}
    if isinstance(raw_answers, dict):
        answers = {str(k): str(v).strip() for k, v in raw_answers.items() if v is not None and str(v).strip()}
    elif isinstance(raw_answers, str) and raw_answers.strip():
        answers = {"free_text": raw_answers.strip()}

    role = state.get("role") or ""
    location = state.get("location") or ""
    seniority = state.get("seniority")
    work_mode = state.get("work_mode")
    explicit_currency = None
    assumptions = list(state.get("assumptions") or [])
    qa_history: List[Dict[str, str]] = list(state.get("qa_history") or [])

    for q in questions:
        qid = str(q.get("id") or "")
        field = str(q.get("field") or "")
        q_text = str(q.get("question") or "")

        ans = answers.get(qid) or answers.get(field) or ""
        if not ans and len(questions) == 1 and "free_text" in answers:
            ans = answers["free_text"]

        if ans:
            qa_history.append(
                QARecord(
                    question_id=qid,
                    field=field,
                    question=q_text,
                    answer=ans,
                ).model_dump()
            )
        else:
            assumptions.append(f"Clarification for '{field}' was left blank; proceeded with '{state.get(field) or 'broad default'}'.")
            continue

        low_ans = ans.lower()
        if low_ans in {"other", "any", "not sure", "anything"}:
            assumptions.append(
                f"User provided non-specific answer ('{ans}') for {field}; retained '{state.get(field) or 'broad scope'}'."
            )
            continue

        if field == "role":
            role = ans
        elif field == "location":
            location = ans
        elif field == "seniority":
            seniority = ans
        elif field == "work_mode":
            work_mode = ans
        elif field == "currency":
            explicit_currency = ans.upper()

    # Re-evaluate country & currency after clarification
    cfg = get_settings()
    # Remove stale location-based currency assumption before re-deriving
    assumptions = [a for a in assumptions if not a.startswith("Defaulted currency to ")]
    country_code, resolved_currency, curr_assumption = infer_country_and_currency(
        location=location,
        explicit_currency=explicit_currency,
        default_country=cfg.adzuna_country,
    )
    if curr_assumption:
        assumptions.append(curr_assumption)

    return {
        "role": role,
        "location": location,
        "seniority": seniority,
        "work_mode": work_mode,
        "currency": resolved_currency,
        "country_code": country_code,
        "user_answers": answers,
        "qa_history": qa_history,
        "clarification_needed": False,
        "clarification_completed": True,
        "assumptions": assumptions,
        "execution_status": "running",
        "current_stage": "Understanding request",
        "stage_history": _append_stage(state, "Clarification received"),
    }


def _fallback_search_plan(
    role: str,
    location: str,
    country_code: str,
    seniority: Optional[str] = None,
) -> SearchPlan:
    role_clean = (role or "Software Engineer").strip()
    low = role_clean.lower()

    if "software engineer" in low or "software developer" in low:
        variants = [
            "Software Engineer",
            "Software Developer",
            "Application Developer",
            "Backend Software Engineer",
            "Full Stack Software Engineer",
        ]
    elif "data analyst" in low:
        variants = [
            "Data Analyst",
            "Business Data Analyst",
            "Business Intelligence Analyst",
            "Reporting Analyst",
        ]
    elif "data scientist" in low:
        variants = ["Data Scientist", "Machine Learning Scientist", "Applied Data Scientist", "Quantitative Analyst"]
    elif "product manager" in low:
        variants = ["Product Manager", "Technical Product Manager", "Associate Product Manager"]
    else:
        variants = [role_clean]
        if seniority and seniority.lower() not in low:
            variants.insert(0, f"{seniority} {role_clean}")

    # Keep user's exact role first if not already
    if role_clean not in variants:
        variants.insert(0, role_clean)
    variants = variants[:5]

    queries = [
        SearchQuerySpec(query=v, location=location, country=country_code, max_pages=2)
        for v in variants[:4]
    ]

    return SearchPlan(
        primary_role=role_clean,
        title_variants=variants,
        target_locations=[location],
        country_code=country_code,
        search_queries=queries,
        broadening_strategy="Expand to broader parent titles and wider regional geography if below target.",
        rationale="Deterministic fallback search plan using role title variants.",
    )


def search_planning_node(state: HirelyticsState) -> Dict[str, Any]:
    """Node 3: Generate a structured SearchPlan using Gemini."""
    cfg = get_settings()
    role = state.get("role") or ""
    location = state.get("location") or ""
    seniority = state.get("seniority")
    work_mode = state.get("work_mode")
    country_code = state.get("country_code") or cfg.adzuna_country
    errors = list(state.get("error_messages") or [])

    plan: Optional[SearchPlan] = None
    llm = _build_gemini_llm(cfg, temperature=0.1)
    if llm is not None:
        try:
            structured_llm = llm.with_structured_output(SearchPlan)
            prompt = (
                f"Create an Adzuna job search plan for:\n"
                f"- Role: {role}\n"
                f"- Location: {location}\n"
                f"- Country code: {country_code}\n"
                f"- Seniority: {seniority or 'Any'}\n"
                f"- Work mode: {work_mode or 'Any'}\n"
                f"- Experience: {state.get('experience') or 'Any'}\n"
                f"- Additional requirements: {state.get('additional_requirements') or 'None'}\n"
            )
            result = structured_llm.invoke(
                [
                    SystemMessage(content=SEARCH_PLANNING_SYSTEM_PROMPT),
                    HumanMessage(content=prompt),
                ]
            )
            if isinstance(result, SearchPlan):
                plan = result
        except Exception as exc:
            logger.warning("Gemini search planning failed; using deterministic plan: %s", exc)
            errors.append(f"Search planning fallback used: {exc}")

    if plan is None:
        plan = _fallback_search_plan(role=role, location=location, country_code=country_code, seniority=seniority)

    return {
        "search_plan": plan.model_dump(),
        "error_messages": errors,
        "current_stage": "Planning searches",
        "stage_history": _append_stage(state, "Planning searches"),
    }


def fetch_jobs_node(state: HirelyticsState) -> Dict[str, Any]:
    """Node 4: Use Gemini bound with @tool `search_jobs` to retrieve live Adzuna postings."""
    cfg = get_settings()
    plan_dict = state.get("search_plan") or {}
    retry_count = int(state.get("retry_count") or 0)
    country_code = str(plan_dict.get("country_code") or state.get("country_code") or cfg.adzuna_country)
    location = str(state.get("location") or "")
    role = str(state.get("role") or "")

    existing_postings = list(state.get("postings") or [])
    executed_queries = list(state.get("search_queries") or [])
    errors = list(state.get("error_messages") or [])

    planned_specs = plan_dict.get("search_queries") or [
        {"query": role, "location": location, "country": country_code, "max_pages": 2}
    ]

    tool_invoked_by_llm = False
    new_postings: List[Dict[str, Any]] = []

    llm = _build_gemini_llm(cfg, temperature=0.0)
    if llm is not None:
        try:
            llm_with_tools = llm.bind_tools([search_jobs])
            plan_summary = "\n".join(
                f"- query='{q.get('query')}', location='{q.get('location')}', country='{q.get('country', country_code)}', pages=1..{q.get('max_pages', 1)}"
                for q in planned_specs[:5]
            )
            prompt = (
                f"Execute job searches for pass retry_count={retry_count}.\n"
                f"Role: {role} | Location: {location} | Country: {country_code}\n"
                f"Planned queries:\n{plan_summary}\n\n"
                f"Call `search_jobs` for each distinct query/location needed (up to 4 tool calls)."
            )
            messages: List[Any] = [
                SystemMessage(content=TOOL_CALLING_SEARCH_SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
            ai_msg = llm_with_tools.invoke(messages)
            tool_calls = getattr(ai_msg, "tool_calls", None) or []

            if tool_calls:
                tool_invoked_by_llm = True
                messages.append(ai_msg)
                for tc in tool_calls[:5]:
                    args = tc.get("args") or {}
                    q_str = str(args.get("query") or role)
                    loc_str = str(args.get("location") or location)
                    page_num = int(args.get("page") or 1)
                    c_code = str(args.get("country") or country_code)

                    tool_result = search_jobs.invoke(
                        {"query": q_str, "location": loc_str, "page": page_num, "country": c_code}
                    )
                    executed_queries.append(f"{q_str} @ {loc_str} (p{page_num}, {c_code})")

                    if isinstance(tool_result, dict):
                        if tool_result.get("status") == "error" and tool_result.get("error"):
                            errors.append(str(tool_result["error"]))
                        new_postings.extend(tool_result.get("postings") or [])

                    messages.append(
                        ToolMessage(
                            content=f"Retrieved {len(tool_result.get('postings') or [])} postings (status={tool_result.get('status')}).",
                            tool_call_id=str(tc.get("id") or "call_0"),
                        )
                    )
        except Exception as exc:
            logger.warning("Gemini tool-calling retrieval encountered an error: %s", exc)
            errors.append(f"Gemini tool-calling fallback triggered: {exc}")

    # Fallback direct tool invocation if Gemini was unavailable or emitted no tool calls
    if not tool_invoked_by_llm:
        for spec in planned_specs[:4]:
            q_str = str(spec.get("query") or role)
            loc_str = str(spec.get("location") or location)
            c_code = str(spec.get("country") or country_code)
            max_pages = min(2, int(spec.get("max_pages") or 1))
            for p_num in range(1, max_pages + 1):
                res = search_jobs.invoke(
                    {"query": q_str, "location": loc_str, "page": p_num, "country": c_code}
                )
                executed_queries.append(f"{q_str} @ {loc_str} (p{p_num}, {c_code})")
                if isinstance(res, dict):
                    if res.get("status") == "error" and res.get("error"):
                        err_msg = str(res["error"])
                        if err_msg not in errors:
                            errors.append(err_msg)
                        break  # Avoid hammering invalid/unconfigured credentials
                    batch_posts = res.get("postings") or []
                    new_postings.extend(batch_posts)
                    if len(batch_posts) < 50:
                        break

    combined_postings = existing_postings + new_postings

    return {
        "postings": combined_postings,
        "search_queries": executed_queries,
        "error_messages": errors,
        "current_stage": "Retrieving jobs",
        "stage_history": _append_stage(state, "Retrieving jobs"),
    }


def _broaden_search_plan(state: HirelyticsState, retry_count: int) -> Dict[str, Any]:
    """Produce a broader SearchPlan for retry 1 (title broadening) and retry 2 (geo broadening)."""
    plan = dict(state.get("search_plan") or {})
    role = str(state.get("role") or "")
    location = str(state.get("location") or "")
    country_code = str(plan.get("country_code") or state.get("country_code") or "us")

    # Strip seniority prefixes on retry
    stripped_role = role
    for prefix in ("senior ", "sr. ", "sr ", "junior ", "jr. ", "jr ", "mid-level ", "lead ", "staff ", "principal "):
        if stripped_role.lower().startswith(prefix):
            stripped_role = stripped_role[len(prefix) :].strip()
            break

    variants = list(plan.get("title_variants") or [role])
    if stripped_role and stripped_role not in variants:
        variants.append(stripped_role)

    # Broaden geography on retry 2 (e.g. "Austin, Texas" -> "Texas", or city -> country)
    broad_location = location
    if retry_count >= 2:
        if "," in location:
            broad_location = location.split(",")[-1].strip()
        else:
            broad_location = "all"

    broad_queries = [
        SearchQuerySpec(query=v, location=broad_location, country=country_code, max_pages=2).model_dump()
        for v in variants[:3]
    ]
    plan["search_queries"] = broad_queries
    return plan


def sufficiency_check_node(state: HirelyticsState) -> Dict[str, Any]:
    """Node 5: Deduplicate postings and decide whether to broaden (max 2 retries) or proceed."""
    cfg = get_settings()
    raw_postings = state.get("postings") or []
    unique_postings, dedup_stats = deduplicate_postings(raw_postings)

    retry_count = int(state.get("retry_count") or 0)
    max_retries = min(2, int(state.get("maximum_retries") or cfg.max_search_retries))
    target = int(state.get("target_postings") or cfg.target_posting_count)
    errors = list(state.get("error_messages") or [])
    limitations = list(state.get("limitations") or [])

    # Check if we hit a fatal credential error (no point retrying Adzuna if unauthenticated)
    fatal_auth_error = any(
        "not configured" in e.lower() or "authentication failed" in e.lower()
        for e in errors
    )

    if len(unique_postings) < target and retry_count < max_retries and not fatal_auth_error:
        next_retry = retry_count + 1
        broadened_plan = _broaden_search_plan(state, next_retry)
        return {
            "unique_postings": unique_postings,
            "retry_count": next_retry,
            "search_plan": broadened_plan,
            "sufficiency_met": False,
            "current_stage": "Removing duplicates",
            "stage_history": _append_stage(state, f"Removing duplicates (retry {next_retry}/{max_retries})"),
        }

    if len(unique_postings) < target:
        limitation_msg = (
            f"Retrieved {len(unique_postings)} unique postings after {retry_count} search broadening "
            f"retry(ies), which is below the configured target of {target}."
        )
        if limitation_msg not in limitations:
            limitations.append(limitation_msg)

    if dedup_stats["duplicates_removed"] > 0:
        logger.info("Deduplicated %d postings -> %d unique.", len(raw_postings), len(unique_postings))

    batch_chunks: List[List[Dict[str, Any]]] = []
    if len(unique_postings) > cfg.batch_size:
        batch_chunks = split_into_batches(unique_postings, batch_size=cfg.batch_size)

    return {
        "unique_postings": unique_postings,
        "sufficiency_met": True,
        "batch_chunks": batch_chunks,
        "limitations": limitations,
        "current_stage": "Removing duplicates",
        "stage_history": _append_stage(state, "Removing duplicates"),
    }


def _finalize_analysis_payload(
    state: HirelyticsState,
    demand,
    compensation,
    skills,
    extra_warnings: List[str],
) -> Dict[str, Any]:
    cfg = get_settings()
    unique_postings = state.get("unique_postings") or []
    distinct_employers = count_distinct_named_employers(unique_postings)
    disclosure_ratio = (
        compensation.salary_disclosing_postings / compensation.total_postings
        if compensation.total_postings > 0
        else 0.0
    )
    overall_confidence = compute_overall_confidence(
        posting_count=len(unique_postings),
        distinct_employers=distinct_employers,
        salary_disclosure_ratio=disclosure_ratio,
        settings=cfg,
    )
    outlook = compute_deterministic_hiring_outlook(
        demand=demand,
        salary_disclosure_pct=compensation.salary_disclosure_pct,
        top_skills_count=len(skills),
        distinct_employers=distinct_employers,
        confidence=overall_confidence,
    )

    limitations = list(state.get("limitations") or [])
    for w in extra_warnings:
        if w and w not in limitations:
            limitations.append(w)

    return {
        "analysis_results": {
            "demand_analysis": demand.model_dump(),
            "compensation_analysis": compensation.model_dump(),
            "skills": [s.model_dump() for s in skills],
            "distinct_named_employers": distinct_employers,
            "overall_confidence": overall_confidence,
            "hiring_outlook": outlook.model_dump(),
        },
        "limitations": limitations,
        "current_stage": "Evaluating hiring difficulty",
        "stage_history": _append_stage(state, "Analyzing salaries & skills"),
    }


def analysis_node(state: HirelyticsState) -> Dict[str, Any]:
    """Node 6: Standard market analysis for <= 200 unique postings."""
    unique_postings = state.get("unique_postings") or []
    currency = str(state.get("currency") or "USD")

    demand = analyze_demand(unique_postings)
    compensation = analyze_compensation(unique_postings, target_currency=currency)

    llm = _build_gemini_llm(temperature=0.0)
    posting_skills, _, skill_warning = extract_skills_per_posting(unique_postings, llm=llm)
    skills = aggregate_skill_counts(posting_skills, total_unique_postings=len(unique_postings))

    warnings = [skill_warning] if skill_warning else []
    return _finalize_analysis_payload(state, demand, compensation, skills, warnings)


def batch_analysis_node(state: BatchWorkerState) -> Dict[str, Any]:
    """Node 7: Parallel batch worker invoked via LangGraph Send API for > 200 postings."""
    llm = _build_gemini_llm(temperature=0.0)
    result = analyze_single_batch(
        batch_index=state["batch_index"],
        total_batches=state["total_batches"],
        postings_chunk=state["postings_chunk"],
        target_currency=state["currency"],
        llm=llm,
    )
    return {"batch_results": [result]}


def merge_analysis_node(state: HirelyticsState) -> Dict[str, Any]:
    """Node 8: Merge >200 batch results and recompute global statistics without median averaging."""
    unique_postings = state.get("unique_postings") or []
    batch_results = state.get("batch_results") or []
    currency = str(state.get("currency") or "USD")

    demand, compensation, skills, warnings = merge_batch_results(
        unique_postings=unique_postings,
        batch_results=batch_results,
        target_currency=currency,
    )
    return _finalize_analysis_payload(state, demand, compensation, skills, warnings)


def _fallback_brief_narrative(
    role: str,
    location: str,
    currency: str,
    demand: Dict[str, Any],
    comp: Dict[str, Any],
    skills: List[Dict[str, Any]],
    outlook: Dict[str, Any],
    unique_postings: List[Dict[str, Any]],
    confidence: ConfidenceLevel,
) -> BriefNarrativeOutput:
    total = int(demand.get("total_unique_postings") or 0)
    last_7 = int(demand.get("posted_last_7_days") or 0)
    med = comp.get("median_salary")
    q1 = comp.get("middle_50_low")
    q3 = comp.get("middle_50_high")
    disc_pct = comp.get("salary_disclosure_pct", 0.0)
    top_sk = [s["skill"] for s in skills[:5]]

    med_str = f"{currency} {med:,.0f}" if med is not None else "undisclosed"
    band_str = (
        f"{currency} {q1:,.0f}–{q3:,.0f}"
        if q1 is not None and q3 is not None
        else "Insufficient salary disclosures"
    )

    if total == 0:
        exec_summary = (
            f"No active job postings were retrieved for {role} in {location} during this run. "
            "This prevents quantitative compensation and skill benchmarking without broader search parameters or API connectivity. "
            "Review run notes and credentials before relaunching."
        )
    else:
        exec_summary = (
            f"Hirelytics analyzed {total} unique postings for {role} in {location}, with {last_7} posted in the last 7 days. "
            f"Among the {disc_pct:.1f}% of postings disclosing compensation, the annualized median is {med_str} "
            f"(middle 50% band: {band_str}). "
            f"Employer demand prioritizes {', '.join(top_sk[:3]) if top_sk else 'core domain competencies'}."
        )

    sample_refs = [f"{p.get('id')} ({p.get('company')})" for p in unique_postings[:5]]
    top_emp = (demand.get("top_employers") or [{}])[0]

    insights: List[MarketInsight] = [
        MarketInsight(
            title="Market Demand & Recency",
            description=f"{total} unique active postings were observed, including {last_7} posted within the last 7 days.",
            confidence=confidence,
            supporting_postings_count=total,
            supporting_evidence=f"Active advertisements from {len(demand.get('top_employers') or [])} top employers; leading employer '{top_emp.get('company', 'N/A')}' accounts for {top_emp.get('posting_count', 0)} posting(s).",
            source_references=sample_refs,
        ),
        MarketInsight(
            title="Compensation & Pay Transparency",
            description=(
                f"Annualized median compensation is {med_str} with a middle 50% band of {band_str}."
                if med is not None
                else "Compensation data is sparsely disclosed across retrieved postings."
            ),
            confidence="High" if disc_pct >= 40 else ("Medium" if disc_pct >= 15 else "Low"),
            supporting_postings_count=int(comp.get("salary_disclosing_postings") or 0),
            supporting_evidence=f"{comp.get('salary_disclosing_postings', 0)} of {total} postings ({disc_pct:.1f}%) disclosed comparable {currency} compensation.",
            source_references=sample_refs,
        ),
    ]
    if skills:
        lead_skill = skills[0]
        insights.append(
            MarketInsight(
                title="Core Technical & Domain Skill Demand",
                description=f"{lead_skill['skill']} is the most requested capability ({lead_skill['percentage']:.1f}% of postings), followed by {', '.join(top_sk[1:4]) or 'adjacent skills'}.",
                confidence=lead_skill.get("confidence", confidence),
                supporting_postings_count=int(lead_skill["posting_count"]),
                supporting_evidence=f"Counted once per unique posting across {total} descriptions.",
                source_references=sample_refs,
            )
        )

    return BriefNarrativeOutput(
        executive_summary=exec_summary,
        market_insights=insights,
        recommendations=Recommendation(
            suggested_job_title=role,
            suggested_salary_band=band_str,
            top_skills_to_prioritize=top_sk,
            sourcing_strategy=(
                f"Target active candidates in {location} highlighting top requested skills "
                + (
                    f"and transparent pay aligned with the {band_str} interquartile band."
                    if q1 is not None and q3 is not None
                    else "and gather live compensation benchmarks once salary disclosures are available."
                )
            ),
            rationale="Grounded in observed posting volume, employer concentration, and salary quartiles.",
        ),
        hiring_outlook=HiringOutlook(**outlook),
        additional_limitations=[],
    )


def brief_generation_node(state: HirelyticsState) -> Dict[str, Any]:
    """Node 9: Synthesize TalentMarketBrief JSON and Markdown grounded in deterministic metrics."""
    cfg = get_settings()
    role = str(state.get("role") or "")
    location = str(state.get("location") or "")
    currency = str(state.get("currency") or "USD")
    unique_postings = state.get("unique_postings") or []
    raw_postings = state.get("postings") or []
    analysis = state.get("analysis_results") or {}
    errors = list(state.get("error_messages") or [])
    assumptions = list(state.get("assumptions") or [])
    limitations = list(state.get("limitations") or [])

    demand = analysis.get("demand_analysis") or analyze_demand(unique_postings).model_dump()
    comp = analysis.get("compensation_analysis") or analyze_compensation(unique_postings, currency).model_dump()
    skills = analysis.get("skills") or []
    confidence: ConfidenceLevel = analysis.get("overall_confidence") or "Low"
    det_outlook = analysis.get("hiring_outlook") or {
        "category": "Competitive",
        "one_line_reason": "Active hiring demand observed across retrieved postings.",
        "confidence": confidence,
    }

    narrative: Optional[BriefNarrativeOutput] = None
    llm = _build_gemini_llm(cfg, temperature=0.2)
    if llm is not None and len(unique_postings) > 0:
        try:
            structured_llm = llm.with_structured_output(BriefNarrativeOutput)
            sample_postings_text = "\n".join(
                f"- id={p.get('id')} | title={p.get('title')} | company={p.get('company')} | salary={p.get('salary_min')}-{p.get('salary_max')} {p.get('currency')}"
                for p in unique_postings[:12]
            )
            prompt = (
                f"Hiring Request: Role={role}, Location={location}, Seniority={state.get('seniority')}, "
                f"WorkMode={state.get('work_mode')}, Currency={currency}\n\n"
                f"Deterministic Demand Metrics:\n{demand}\n\n"
                f"Deterministic Compensation Metrics:\n{comp}\n\n"
                f"Top Aggregated Skills:\n{skills[:12]}\n\n"
                f"Baseline Hiring Outlook:\n{det_outlook}\n\n"
                f"Sample Source Postings:\n{sample_postings_text}\n"
            )
            res = structured_llm.invoke(
                [
                    SystemMessage(content=BRIEF_SYNTHESIS_SYSTEM_PROMPT),
                    HumanMessage(content=prompt),
                ]
            )
            if isinstance(res, BriefNarrativeOutput):
                narrative = res
        except Exception as exc:
            logger.warning("Gemini brief narrative synthesis failed; using deterministic synthesis: %s", exc)
            errors.append(f"Brief synthesis fallback triggered: {exc}")

    if narrative is None:
        narrative = _fallback_brief_narrative(
            role=role,
            location=location,
            currency=currency,
            demand=demand,
            comp=comp,
            skills=skills,
            outlook=det_outlook,
            unique_postings=unique_postings,
            confidence=confidence,
        )

    for lim in narrative.additional_limitations:
        if lim and lim not in limitations:
            limitations.append(lim)

    # Always include core proxy limitation
    proxy_lim = (
        "Job postings measure advertised hiring demand and do not directly measure qualified candidate supply."
    )
    if proxy_lim not in limitations:
        limitations.append(proxy_lim)

    qa_records = [QARecord(**qa) for qa in (state.get("qa_history") or [])]
    questions_asked = [ClarificationQuestion(**q) for q in (state.get("clarification_questions") or [])]
    batch_results = state.get("batch_results") or []

    run_notes = RunNotes(
        thread_id=str(state.get("thread_id") or "unknown"),
        questions_asked=questions_asked,
        answers_received=dict(state.get("user_answers") or {}),
        qa_history=qa_records,
        search_queries_executed=list(state.get("search_queries") or []),
        raw_postings_retrieved=len(raw_postings),
        unique_postings_analyzed=len(unique_postings),
        retry_count=int(state.get("retry_count") or 0),
        batch_processing_used=len(batch_results) > 0,
        batch_count=len(batch_results),
        assumptions=assumptions,
        limitations=limitations,
        errors=errors,
    )

    brief = TalentMarketBrief(
        hiring_request=HiringRequestSummary(
            role=role,
            location=location,
            seniority=state.get("seniority"),
            experience=state.get("experience"),
            work_mode=state.get("work_mode"),
            currency=currency,
            additional_requirements=state.get("additional_requirements"),
        ),
        executive_summary=narrative.executive_summary,
        demand_analysis=demand,
        compensation_analysis=comp,
        skills=skills,
        top_employers=demand.get("top_employers") or [],
        market_insights=narrative.market_insights,
        recommendations=narrative.recommendations,
        hiring_outlook=narrative.hiring_outlook,
        run_notes=run_notes,
        qa_history=qa_records,
        postings_analyzed=len(unique_postings),
        assumptions=assumptions,
        data_sources=["Adzuna Jobs API"] if unique_postings else ["Adzuna Jobs API (no postings returned)"],
        limitations=limitations,
        source_postings=[JobPosting(**p) for p in unique_postings[:50]],
    )
    markdown_text = render_markdown_brief(brief)
    brief.markdown_report = markdown_text

    return {
        "final_brief": brief.model_dump(),
        "markdown_report": markdown_text,
        "run_notes": run_notes.model_dump(),
        "limitations": limitations,
        "error_messages": errors,
        "current_stage": "Generating report",
        "stage_history": _append_stage(state, "Generating report"),
    }


def validation_node(state: HirelyticsState) -> Dict[str, Any]:
    """Node 10: Validate TalentMarketBrief against Pydantic schema and invariants."""
    raw_brief = state.get("final_brief")
    errors = list(state.get("error_messages") or [])
    validation_errors: List[str] = []

    if not raw_brief:
        validation_errors.append("final_brief missing from state.")
        return {
            "validation_passed": False,
            "validation_errors": validation_errors,
            "execution_status": "failed",
            "current_stage": "Failed",
            "stage_history": _append_stage(state, "Validation failed"),
        }

    try:
        validated = TalentMarketBrief.model_validate(raw_brief)
        expected_count = len(state.get("unique_postings") or [])
        if validated.postings_analyzed != expected_count:
            validated.postings_analyzed = expected_count
        if not validated.markdown_report:
            validated.markdown_report = render_markdown_brief(validated)

        status = "completed_with_warnings" if errors else "completed"
        return {
            "final_brief": validated.model_dump(),
            "markdown_report": validated.markdown_report,
            "validation_passed": True,
            "validation_errors": [],
            "execution_status": status,
            "current_stage": "Completed",
            "stage_history": _append_stage(state, "Completed"),
        }
    except Exception as exc:
        validation_errors.append(str(exc))
        logger.error("Brief Pydantic validation failed: %s", exc)
        return {
            "validation_passed": False,
            "validation_errors": validation_errors,
            "error_messages": errors + validation_errors,
            "execution_status": "failed",
            "current_stage": "Validation failed",
            "stage_history": _append_stage(state, "Validation failed"),
        }
