# Hirelytics — 2–3 Minute Demo Walkthrough Script

> **Recording Note:** This script is prepared for the developer to record a 2–3 minute walkthrough once `.env` is configured with `GEMINI_API_KEY`, `ADZUNA_APP_ID`, and `ADZUNA_APP_KEY`.

---

## 0:00 – 0:25 | Product & Architecture Intro
- **Show:** Hirelytics Dashboard (`http://localhost:5173`) and briefly reference the Mermaid graph in `README.md`.
- **Say:**
  "Hi, I'm presenting **Hirelytics** — *Know the market. Hire smarter.* — an AI-powered Talent Market Intelligence Agent built for the Joveo AI Enablement Engineer Fellowship. Under the hood, Hirelytics is a 10-node LangGraph `StateGraph` powered exclusively by Google Gemini (`ChatGoogleGenerativeAI`), live Adzuna Jobs API retrieval, and a React + TypeScript SaaS dashboard."

## 0:25 – 0:55 | State Design & Human-in-the-Loop (`Engineer, Texas`)
- **Action:** Click **New Market Analysis**, click the **Ambiguous (Engineer, Texas)** preset, and click **Analyze Talent Market**.
- **Show:** The live Progress Tracker hitting `Checking request clarity` and pausing with the Clarification UI (`interrupt()`).
- **Say:**
  "Notice what happens with an underspecified request like *Engineer, Texas*. `intake_node` evaluates clarity and routes to `clarification_node`, which pauses execution using LangGraph's `interrupt()` backed by `MemorySaver`. The backend holds the checkpoint cleanly on this `thread_id`."
- **Action:** Select **Software Engineer** and **Austin, Texas**, then click **Submit & Resume Analysis**.
- **Say:**
  "When I submit my answers, the frontend calls `/api/analysis/resume` with the same `thread_id`, and the backend resumes the paused graph with `Command(resume=answers)`. Notice it does not restart—it updates `HirelyticsState`, records the Q&A and the USD currency assumption, and moves directly into search planning."

## 0:55 – 1:40 | Gemini Tool Calling, Real Retrieval & Sufficiency Retries
- **Show:** Live stages advancing through `Planning searches` → `Retrieving jobs` → `Removing duplicates` → `Analyzing salaries` → `Extracting skills` → `Generating report`.
- **Say:**
  "In `search_planning_node`, Gemini generates title variants like *Software Engineer*, *Software Developer*, and *Backend Software Engineer*. Then `fetch_jobs_node` binds our LangChain `@tool search_jobs` to Gemini using `bind_tools`, so the model chooses which queries and pages to fetch from Adzuna. Next, `sufficiency_check_node` deduplicates by API ID, normalized URL, and `(title, company, location)` signature—broadening up to a strict maximum of two retries if volume is below target, or fanning out via LangGraph's `Send` API if more than 200 postings are retrieved."

## 1:40 – 2:30 | Market Analysis, Final Report & Evidence
- **Show:** Completed **Talent Market Brief** report. Scroll through Key Metrics, Hiring Outlook badge, Compensation quartile chart, Skills horizontal bar chart, Top Employers, and click **View Sources** and **Run Notes**.
- **Say:**
  "Every statistical metric here—annualized median salary, middle 50% band (Q1–Q3), salary disclosure rate, and single-count-per-posting skill frequencies—is computed deterministically in NumPy and Pandas rather than letting the LLM guess numbers. Gemini then synthesizes the executive summary, confidence-tagged insights, and hiring outlook grounded strictly in those metrics. Every insight links back to real Adzuna postings in **View Sources**, and **Run Notes** documents every query, retry, Q&A, assumption, and limitation. Finally, I can export the validated Pydantic brief as JSON or Markdown in one click."
