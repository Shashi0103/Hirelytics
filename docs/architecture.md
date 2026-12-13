# Hirelytics Technical Architecture Write-Up

## 1. Architecture: Graph, State, Nodes, and Design Decisions

Hirelytics is built around an explicit 10-node **LangGraph `StateGraph`** (`backend/app/agent/graph.py`) backed by a strongly typed `HirelyticsState` (`TypedDict`) and Pydantic v2 output schemas (`TalentMarketBrief`).

**Nodes & Flow:**
1. `intake_node`: Normalizes request fields, infers country code (`us`, `in`, `gb`, etc.) and default currency (recording an explicit assumption whenever currency is inferred), and evaluates request clarity using Google Gemini (`gemini-2.5-flash` via `ClarityAssessment`) reinforced by deterministic ambiguity guards.
2. `clarification_node`: Pauses the graph via LangGraph `interrupt()` when clarity is insufficient and applies user answers upon `Command(resume=...)`.
3. `search_planning_node`: Produces a structured `SearchPlan` with 3–5 realistic title variants and Adzuna query specs.
4. `fetch_jobs_node`: Binds the LangChain `@tool search_jobs` to `ChatGoogleGenerativeAI` (`bind_tools`), executes LLM-chosen queries against the live Adzuna Jobs API, and aggregates normalized `JobPosting` objects.
5. `sufficiency_check_node`: Deduplicates postings across API ID, normalized URL (tracking parameters stripped), and normalized `(title, company, location)` signature. If unique postings fall below `TARGET_POSTING_COUNT` (default 30) and `retry_count < 2`, it broadens the `SearchPlan` (stripping seniority modifiers, then widening geography) and routes back to `fetch_jobs_node`.
6. `analysis_node` / `batch_analysis_node` + `merge_analysis_node`: Routes `<= 200` postings to `analysis_node`, and `> 200` postings via LangGraph's **`Send` API** to parallel `batch_analysis_node` workers (`<= 200` each) followed by `merge_analysis_node`.
7. `brief_generation_node` & `validation_node`: Synthesizes grounded narrative via Gemini (`BriefNarrativeOutput`), assembles `TalentMarketBrief`, renders Markdown, and validates all Pydantic invariants.

**Key Design Decision — Separation of Reasoning vs. Arithmetic:**
Gemini handles semantic tasks (ambiguity detection, query planning, tool selection, skill extraction, executive synthesis), while **all statistical calculations** (annualization, min/max/median/Q1/Q3, employer share, skill deduplication per posting, confidence scoring) execute deterministically in Python/NumPy/Pandas. For `> 200` postings, batches preserve raw annualized salary observations and per-posting skill sets so `merge_analysis_node` computes exact global quartiles rather than averaging batch medians.

**Verified Live Runs (Gemini `gemini-2.5-flash` + Adzuna API):**
- `samples/clear_request/` (`Data Analyst, Bangalore, Mid-level, INR`): Skipped clarification; retrieved 180 raw → **151 unique postings**; `INR 1,325,000` median (`30.5%` salary disclosure); top skills: SQL (`17.2%`), Data Analysis (`16.6%`), Business Intelligence (`15.2%`).
- `samples/ambiguous_request/` (`Engineer, Texas` → `Software Engineer, Austin, Texas`): Triggered `interrupt()` with 3 questions, resumed same thread via `Command(resume=...)`, recorded `USD` location-derived assumption; retrieved 200 raw → **179 unique postings**; `$144,826` median (`100.0%` disclosure); top skills: Artificial Intelligence (`19.6%`), Software Engineering (`16.2%`), Software Development (`10.1%`).

---

## 2. Human-in-the-Loop: Pause & Resumption

- **Where it pauses:** When `intake_node` sets `clarification_needed=True` (e.g., `"Engineer, Texas"`), Conditional Edge 1 (`route_after_intake`) routes to `clarification_node`. `clarification_node` calls `interrupt({"thread_id", "questions", "message"})`, persisting the graph checkpoint in `MemorySaver` and surfacing `"awaiting_clarification"` via `GET /api/analysis/{thread_id}/status`.
- **How it resumes:** The frontend renders dynamic radio/text controls and posts answers to `POST /api/analysis/resume` with the **same `thread_id`**. The session manager invokes `hirelytics_graph.stream(Command(resume=answers), config={"configurable": {"thread_id": thread_id}})`. LangGraph restores the exact checkpoint, injects `answers` as the return value of `interrupt()`, updates `role`, `location`, `qa_history`, and `clarification_completed=True`, and continues straight into `search_planning_node` without restarting or repeating questions.

---

## 3. Failure Modes & Mitigations

- **Missing/Invalid Credentials or API Errors:** `adzuna_tool.py` uses `httpx` timeouts (15s) and bounded exponential backoff (`retry_sync`) for HTTP `429`/`5xx`/timeouts. Fatal auth errors (`401`/`403` or unconfigured keys) short-circuit retries immediately and populate `run_notes.errors` without crashing or fabricating postings.
- **Vague User Clarification Answers:** Answers like `"Other"` or `"anything"` (or skipped optional questions such as `seniority`) are recorded in `assumptions` and proceed forward rather than looping infinitely.
- **Missing, Predicted, or Mixed-Period Salaries:** Missing values are skipped (never treated as zero—e.g., 105 of 151 Bangalore postings had undisclosed pay), inconsistent `min > max` pairs are swapped, hourly/daily/weekly/monthly figures are annualized, and non-target currencies are excluded rather than mixed without verified FX rates.
- **LLM Structured Output or Quota Failure:** Every Gemini step (`intake`, `search_planning`, `fetch_jobs`, `skill_analyzer`, `brief_generation`) has a deterministic Python fallback that records a limitation notice in `run_notes` so factual results still validate.

---

## 4. What's Next (With More Time)

1. **Durable Checkpointing:** Replace `MemorySaver` with `PostgresSaver` (or SQLite checkpointer) so paused HITL threads survive server restarts and horizontal scaling.
2. **Multi-Source Aggregation & Live FX:** Add secondary public job APIs alongside Adzuna and integrate a daily FX feed for multi-currency normalization.
3. **Server-Sent Events (SSE):** Stream node-by-node LangGraph updates over SSE instead of 750ms HTTP polling.
4. **LLM-as-a-Judge & Regression Evals:** Add automated evaluation fixtures measuring skill-extraction precision/recall and grounding fidelity across diverse roles.
