# Hirelytics — One-Page Technical Write-Up

**Project:** Hirelytics (*"Know the market. Hire smarter."*) — AI-Powered Talent Market Intelligence Platform  
**Stack:** LangGraph (`StateGraph`, `MemorySaver`, `interrupt`, `Command`, `Send`), Google Gemini (`gemini-2.5-flash`), Adzuna Jobs API, FastAPI, Pydantic v2, Pandas/NumPy, React + TypeScript.

---

## 1. Architecture — Graph, State, and Design Rationale

Hirelytics is implemented as a 10-node **LangGraph `StateGraph`** ([`graph.py`](../backend/app/agent/graph.py)) backed by a typed `HirelyticsState` (`TypedDict` in [`state.py`](../backend/app/agent/state.py)) and validated end-to-end against a Pydantic v2 `TalentMarketBrief` schema ([`schemas.py`](../backend/app/agent/schemas.py)).

```
START → intake_node ─┬─[ambiguous]─→ clarification_node (interrupt/resume) ─┐
                     └─[clear]──────────────────────────────────────────────┴─→ search_planning_node
  → fetch_jobs_node → sufficiency_check_node ─┬─[insufficient & retry < 2]─→ fetch_jobs_node
                                              ├─[<= 200 postings]──────────→ analysis_node ──────┐
                                              └─[> 200 postings via Send]──→ batch_analysis_node ─→ merge_analysis_node ─┴─→ brief_generation_node → validation_node → END
```

**Why this state & graph structure:**
- **Grouped `HirelyticsState`:** State is partitioned into request parameters (`role`, `location`, `seniority`, `currency`, `country_code`), HITL state (`clarification_needed`, `clarification_questions`, `user_answers`, `qa_history`), retrieval control (`search_plan`, `postings`, `unique_postings`, `retry_count`), parallel analysis state (`batch_chunks`, `batch_results` with an append reducer), and audit metadata (`assumptions`, `limitations`, `run_notes`). Keeping these explicit in a single typed dictionary makes every state transition inspectable and checkpoint-serializable.
- **Reasoning vs. Arithmetic Separation:** Gemini (`ChatGoogleGenerativeAI`) handles semantic decisions—clarity assessment, search variant planning, `@tool search_jobs` invocation via `bind_tools`, skill extraction, and executive synthesis—while all arithmetic (salary annualization, min/Q1/median/Q3, employer concentration, single-count-per-posting skill aggregation, and confidence scoring) runs deterministically in Python/NumPy/Pandas.
- **Observation-Preserving Batching (`>200` postings):** Instead of averaging batch medians, `batch_analysis_node` (fanned out via LangGraph's `Send` API) preserves raw annualized salary observations and per-posting skill sets so `merge_analysis_node` computes exact global quartiles with zero double counting.

---

## 2. Human-in-the-Loop — Pause & Resumption

- **Where it pauses:** After `intake_node` evaluates request clarity (combining Gemini structured output with deterministic guards for generic titles like `"Engineer"` or state-wide locations like `"Texas"`), `route_after_intake` routes to `clarification_node`. Inside `clarification_node`, calling `interrupt({"thread_id", "questions", "message"})` halts graph execution, saves the full state snapshot in `MemorySaver`, and exposes `"awaiting_clarification"` with structured radio/text questions on `GET /api/analysis/{thread_id}/status`.
- **How resuming works:** The user's answers are posted to `POST /api/analysis/resume` with the **original `thread_id`**. `AnalysisSessionManager` calls `hirelytics_graph.stream(Command(resume=answers), config={"configurable": {"thread_id": thread_id}})`. LangGraph restores the exact checkpoint, returns `answers` from `interrupt()`, updates `role`, `location`, `qa_history`, and location-derived currency `assumptions`, marks `clarification_completed=True`, and flows straight into `search_planning_node` without restarting or re-asking questions.

---

## 3. Failure Modes — What the Agent Gets Wrong and Why

1. **Adzuna Location & Seniority Bleed:** Adzuna's `where` parameter expands to nearby suburbs/metros and keyword search matches adjacent seniorities. In our live `"Software Engineer, Austin, Texas"` run (`179` unique postings), results included `Bee Cave, Travis County` and senior/manager titles (`Staff`, `Principal`, `Engineering Manager`), slightly widening the salary spread (`$56,883–$299,000`).
2. **Adzuna Index Freshness & Partial Salary Disclosures:** Adzuna occasionally retains stale listings (our live Bangalore `Data Analyst` run included entries dated 2020–2024 alongside recent 2026 posts) and only `30.5%` (`46/151`) disclosed pay. Conversely, US Adzuna results reported `100%` salaries, partly because Adzuna supplies single-point/predicted estimates (`salary_min == salary_max`), which inflates apparent disclosure completeness if not flagged via `raw_salary_is_predicted`.
3. **Truncated Descriptions Suppress Skill Recall:** Adzuna search results return short description snippets (~250–500 chars) rather than full job pages. Consequently, even core tools show modest absolute percentages (e.g., `SQL` at `17.2%` in Bangalore Data Analyst postings), and Gemini occasionally extracts broad categories (`Software Engineering`, `Data Analysis`) alongside concrete skills unless tightly constrained.
4. **LLM Latency & Non-Durable Checkpoints:** Chunked Gemini skill extraction over 150–180 postings takes ~60–90s sequentially, and `MemorySaver` loses all paused/completed threads whenever the backend restarts.

---

## 4. What's Next (With More Time)

1. **Durable Checkpointing (`PostgresSaver`):** Persist `StateGraph` checkpoints in Postgres so HITL sessions and report history survive restarts and scale horizontally.
2. **Post-Retrieval Relevance & Recency Filtering:** Add a deterministic/LLM relevance filter after deduplication to score title seniority alignment and optionally exclude stale (>180-day) listings, while surfacing `salary_is_predicted` clearly in compensation charts.
3. **Canonical Skill Taxonomy & Async Batching:** Run `extract_skills_per_posting` chunks concurrently with `asyncio.gather` (cutting end-to-end latency 3–5×) and map extracted terms against a curated skill ontology to separate concrete tools from generic phrases.
4. **Multi-Source Aggregation & Regression Evals:** Pair Adzuna with a second job API, add live FX conversion, stream progress via SSE instead of 750ms polling, and run automated golden-set evals for skill precision and summary grounding.
