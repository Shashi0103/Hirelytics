# Hirelytics — AI-Powered Talent Market Intelligence Platform

> **Know the market. Hire smarter.**

Hirelytics is an agentic Talent Market Research platform built with **LangGraph**, **Google Gemini (`langchain-google-genai`)**, **Adzuna Jobs API**, **FastAPI**, and **React + TypeScript**. It helps recruiters, staffing teams, and hiring managers benchmark talent markets before launching recruitment campaigns by answering four core questions:

1. **Demand & Volume:** How many relevant jobs are currently being advertised?
2. **Compensation:** What salary range (median and middle 50% band) should an employer expect to offer?
3. **Skills Demand:** Which technical and professional skills are most frequently requested?
4. **Hiring Outlook:** How competitive or difficult will hiring for this role be?

---

## Architecture Overview

```mermaid
flowchart TD
    START([START]) --> Intake[intake_node<br/>Normalize & Assess Clarity]
    Intake --> Clarity{Clarification Needed?}
    Clarity -- Ambiguous --> Clarify[clarification_node<br/>interrupt & wait]
    Clarify -- Command resume --> Plan[search_planning_node<br/>Title Variants & Queries]
    Clarity -- Clear --> Plan
    Plan --> Fetch[fetch_jobs_node<br/>Gemini bind_tools + search_jobs]
    Fetch --> Suff[sufficiency_check_node<br/>Normalize & Deduplicate]
    Suff --> Enough{Sufficient or<br/>retries == 2?}
    Enough -- Insufficient & retry < 2 --> Fetch
    Enough -- "<= 200 postings" --> Analyze[analysis_node<br/>Demand, Salary, Skills]
    Enough -- "> 200 postings (Send API)" --> Batch[batch_analysis_node<br/>Parallel <=200 chunks]
    Batch --> Merge[merge_analysis_node<br/>Pool Observations & Recompute]
    Analyze --> Brief[brief_generation_node<br/>Structured Output + Markdown]
    Merge --> Brief
    Brief --> Validate[validation_node<br/>Pydantic Invariants]
    Validate --> ENDNode([END])
```

---

## Key Features

- **Explicit LangGraph `StateGraph`:** 10 modular nodes with two critical conditional edges (clarity decision & posting sufficiency / broadening / batch routing).
- **Human-in-the-Loop (`interrupt()` + `Command(resume=...)`):** Pauses execution on underspecified requests (e.g., `"Engineer, Texas"`), renders dynamic radio/text clarification UI, and resumes the **exact same `thread_id`** via `MemorySaver` without restarting.
- **Gemini Exclusive LLM Integration (`ChatGoogleGenerativeAI`):** Handles clarity detection, search planning, `@tool` invocation (`bind_tools([search_jobs])`), semantic skill extraction, and grounded narrative synthesis.
- **Live Adzuna Jobs API Integration:** Retrieves real job postings via `@tool search_jobs`, normalizes periods/currencies into canonical `JobPosting` records, and deduplicates across API ID, normalized URL, and `(title, company, location)`.
- **Search Broadening (Max 2 Retries):** Automatically widens title variants and geographic scope when unique postings fall below `TARGET_POSTING_COUNT`, capped strictly at 2 retries.
- **Deterministic Market Analytics (NumPy / Pandas):** Computes annualized min, max, median, Q1, Q3, middle 50% band, disclosure percentage, employer share, and recency distribution in Python—never delegating math to the LLM.
- **>200 Postings Batch Processing (`Send` API):** Splits large datasets into `<= 200` chunks, preserves raw annualized salary observations and per-posting skill sets, and recomputes true global quartiles without averaging batch medians or double-counting postings.
- **Pydantic Structured Output & Dual Export:** Validates `TalentMarketBrief` end-to-end and exports both JSON and readable Markdown.
- **Enterprise SaaS Dashboard:** React + TypeScript + Tailwind CSS + Recharts interface with live backend stage polling, clarification UI, compensation/skills charts, source evidence modal, saved reports, and settings diagnostics.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Agent & LLM** | LangGraph (`StateGraph`, `MemorySaver`, `interrupt`, `Command`, `Send`), LangChain (`@tool`), Google Gemini (`langchain-google-genai`) |
| **Backend API** | Python 3.11+, FastAPI, Pydantic v2, Pandas, NumPy, HTTPX, Uvicorn |
| **Jobs Data** | Adzuna Jobs API (`https://developer.adzuna.com/`) |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React, Axios |
| **Testing** | Pytest, FastAPI `TestClient` |

---

## LangGraph Workflow & State Schema

The shared typed state (`HirelyticsState` in `backend/app/agent/state.py`) tracks:

- **Request parameters:** `role`, `location`, `seniority`, `experience`, `work_mode`, `currency`, `country_code`, `additional_requirements`
- **HITL state:** `clarification_needed`, `clarification_completed`, `clarification_questions`, `user_answers`, `qa_history`
- **Retrieval & retry control:** `search_plan`, `search_queries`, `postings`, `unique_postings`, `retry_count`, `maximum_retries`, `target_postings`, `sufficiency_met`
- **Analysis & batching:** `analysis_results`, `batch_chunks`, `batch_results` (merged via list reducer for parallel `Send` workers)
- **Outputs & telemetry:** `final_brief`, `markdown_report`, `validation_passed`, `validation_errors`, `execution_status`, `current_stage`, `stage_history`, `error_messages`, `assumptions`, `limitations`, `run_notes`

### Analysis Methodology

- **Salary Normalization (`backend/app/services/salary_analyzer.py`):**
  - Converts hourly (`× 2,080`), daily (`× 260`), weekly (`× 52`), and monthly (`× 12`) rates to annual figures.
  - Missing salaries are strictly skipped and **never treated as zero**.
  - Different currencies are never mixed without verified conversion; non-comparable currency records are counted and disclosed.
- **Skill Extraction & Normalization (`backend/app/services/skill_analyzer.py`):**
  - Uses Gemini structured extraction (`BatchSkillExtractionOutput`) with canonical alias normalization (`Postgres` → `PostgreSQL`, `Amazon Web Services` → `AWS`, `JS` → `JavaScript`, `Node` → `Node.js`, `k8s` → `Kubernetes`).
  - Counts each skill **at most once per unique posting**.
- **Confidence Scoring (`backend/app/services/market_analyzer.py`):**
  - Combines configurable thresholds for posting volume, distinct named employers, and salary disclosure ratio into `High`, `Medium`, or `Low` confidence.
- **Hiring Outlook:**
  - Strictly categorized as `Favourable`, `Competitive`, or `Hard to fill`, with a one-line justification and explicit proxy disclaimer (posting volume measures advertised demand, not qualified candidate supply).

---

## Setup & Local Execution

### 1. Prerequisites
- Python 3.11+
- Node.js 18+ (tested on Node 22)
- Google Gemini API Key (`GEMINI_API_KEY`)
- Adzuna Developer App ID & Key (`ADZUNA_APP_ID`, `ADZUNA_APP_KEY`) from [developer.adzuna.com](https://developer.adzuna.com/)

### 2. Environment Configuration

Copy `.env.example` to `.env` in the repository root and set your credentials:

```bash
cp .env.example .env
```

Required variables:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
ADZUNA_APP_ID=your_adzuna_app_id_here
ADZUNA_APP_KEY=your_adzuna_app_key_here
ADZUNA_COUNTRY=us
```

### 3. Backend Execution

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Frontend Execution

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests to `http://localhost:8000`.

### 5. Running Tests

From the repository root:

```bash
backend\.venv\Scripts\python.exe -m pytest tests -v
```

### 6. Regenerating Sample Runs with Live Credentials

```bash
backend\.venv\Scripts\python.exe backend\scripts\generate_samples.py
```

---

## FastAPI Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Service health, Gemini/Adzuna configuration status, checkpointer note |
| `GET` | `/api/analyses` | List active & completed threads in the current server session |
| `POST` | `/api/analysis/start` | Start a new LangGraph market intelligence execution (`thread_id`) |
| `POST` | `/api/analysis/resume` | Resume a paused thread with `Command(resume=answers)` |
| `GET` | `/api/analysis/{thread_id}/status` | Live execution stage, posting counts, and interrupt questions |
| `GET` | `/api/analysis/{thread_id}/result` | Retrieve validated `TalentMarketBrief` JSON |
| `GET` | `/api/analysis/{thread_id}/export/json` | Download brief as `.json` |
| `GET` | `/api/analysis/{thread_id}/export/markdown` | Download brief as `.md` |

---

## Sample Runs

- `samples/clear_request/` (`Data Analyst`, `Bangalore`, `Mid-level`, `INR`): skips clarification and executes directly.
- `samples/ambiguous_request/` (`Engineer`, `Texas`): pauses via `interrupt()`, collects `"Software Engineer"` and `"Austin, Texas"`, resumes via `Command(resume=...)` on the same thread, and records the location-derived `USD` currency assumption.

> **Note on Current Sample Files:** In the build environment where `GEMINI_API_KEY` and `ADZUNA_APP_ID`/`ADZUNA_APP_KEY` were not set, running `generate_samples.py` honestly recorded `0` postings and the missing-credential error rather than fabricating any job data. Once credentials are added to `.env`, re-running `generate_samples.py` populates both samples with live Adzuna & Gemini results.

---

## Known Limitations

1. **In-Memory Checkpointer:** Uses LangGraph `MemorySaver`, so active/completed threads do not persist across backend server restarts (Saved Reports in the frontend persist in browser `localStorage`).
2. **Posting Volume vs. Candidate Supply:** Job postings measure employer advertisement volume, not the size or availability of qualified local talent.
3. **Salary Disclosure Variance:** Many employers omit compensation ranges on job boards; median/quartile figures reflect disclosing postings only.
4. **Cross-Currency Aggregation:** Postings in currencies differing from the target currency are excluded rather than converted with hardcoded exchange rates.
