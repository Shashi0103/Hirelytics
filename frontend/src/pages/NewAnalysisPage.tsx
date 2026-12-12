import React, { useState } from "react";
import { AlertCircle, Radar, Sparkles } from "lucide-react";
import { ClarificationPanel } from "../components/ClarificationPanel";
import { ProgressTracker } from "../components/ProgressTracker";
import { ReportView } from "../components/ReportView";
import type {
  AnalysisStatusResponse,
  StartAnalysisPayload,
  TalentMarketBrief,
} from "../types/hirelytics";

interface NewAnalysisPageProps {
  threadId: string | null;
  statusInfo: AnalysisStatusResponse | null;
  brief: TalentMarketBrief | null;
  error: string | null;
  isSubmitting: boolean;
  isBriefSaved: boolean;
  onStart: (payload: StartAnalysisPayload) => Promise<void>;
  onSubmitClarification: (answers: Record<string, string>) => Promise<void>;
  onToggleSave: (brief: TalentMarketBrief) => void;
  onReset: () => void;
}

export const NewAnalysisPage: React.FC<NewAnalysisPageProps> = ({
  threadId,
  statusInfo,
  brief,
  error,
  isSubmitting,
  isBriefSaved,
  onStart,
  onSubmitClarification,
  onToggleSave,
  onReset,
}) => {
  const [role, setRole] = useState("");
  const [location, setLocation] = useState("");
  const [seniority, setSeniority] = useState("");
  const [experience, setExperience] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [currency, setCurrency] = useState("");
  const [additionalRequirements, setAdditionalRequirements] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!role.trim() || !location.trim()) return;
    await onStart({
      role: role.trim(),
      location: location.trim(),
      seniority: seniority.trim() || undefined,
      experience: experience.trim() || undefined,
      work_mode: workMode.trim() || undefined,
      currency: currency.trim() || undefined,
      additional_requirements: additionalRequirements.trim() || undefined,
    });
  };

  const fillExample = (preset: "clear" | "ambiguous") => {
    if (preset === "clear") {
      setRole("Data Analyst");
      setLocation("Bangalore");
      setSeniority("Mid-level");
      setExperience("3-5 years");
      setWorkMode("Hybrid");
      setCurrency("INR");
      setAdditionalRequirements("SQL, Python, BI dashboards");
    } else {
      setRole("Engineer");
      setLocation("Texas");
      setSeniority("");
      setExperience("");
      setWorkMode("");
      setCurrency("");
      setAdditionalRequirements("");
    }
  };

  if (brief) {
    return (
      <ReportView
        brief={brief}
        isSaved={isBriefSaved}
        onToggleSave={onToggleSave}
        onStartNew={onReset}
      />
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">New Market Analysis</h1>
        <p className="mt-1 text-sm text-slate-600">
          Submit a hiring request. The LangGraph agent evaluates clarity, searches live job postings, and generates an evidence-backed Talent Market Brief.
        </p>
      </div>

      {!statusInfo && (
        <form
          onSubmit={handleSubmit}
          className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
            <span className="text-sm font-semibold text-slate-800">Hiring Request Parameters</span>
            <div className="flex items-center gap-2 text-xs">
              <span className="text-slate-400">Presets:</span>
              <button
                type="button"
                onClick={() => fillExample("clear")}
                className="rounded-md border border-slate-200 px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50"
              >
                Clear (Data Analyst, Bangalore)
              </button>
              <button
                type="button"
                onClick={() => fillExample("ambiguous")}
                className="rounded-md border border-indigo-200 bg-indigo-50 px-2.5 py-1 font-medium text-indigo-700 hover:bg-indigo-100"
              >
                Ambiguous (Engineer, Texas)
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="role" className="block text-sm font-medium text-slate-700">
                Job Role <span className="text-rose-500">*</span>
              </label>
              <input
                id="role"
                type="text"
                required
                value={role}
                onChange={(e) => setRole(e.target.value)}
                placeholder="e.g. Senior Software Engineer, Data Analyst"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>

            <div>
              <label htmlFor="location" className="block text-sm font-medium text-slate-700">
                Location <span className="text-rose-500">*</span>
              </label>
              <input
                id="location"
                type="text"
                required
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="e.g. Austin, Texas or Bangalore"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>

            <div>
              <label htmlFor="seniority" className="block text-sm font-medium text-slate-700">
                Seniority <span className="text-xs font-normal text-slate-400">(optional)</span>
              </label>
              <select
                id="seniority"
                value={seniority}
                onChange={(e) => setSeniority(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              >
                <option value="">Any / Not specified</option>
                <option value="Entry-level">Entry-level</option>
                <option value="Mid-level">Mid-level</option>
                <option value="Senior">Senior</option>
                <option value="Staff / Principal">Staff / Principal</option>
                <option value="Lead / Manager">Lead / Manager</option>
              </select>
            </div>

            <div>
              <label htmlFor="experience" className="block text-sm font-medium text-slate-700">
                Experience Range <span className="text-xs font-normal text-slate-400">(optional)</span>
              </label>
              <input
                id="experience"
                type="text"
                value={experience}
                onChange={(e) => setExperience(e.target.value)}
                placeholder="e.g. 3-5 years"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>

            <div>
              <label htmlFor="workMode" className="block text-sm font-medium text-slate-700">
                Work Mode <span className="text-xs font-normal text-slate-400">(optional)</span>
              </label>
              <select
                id="workMode"
                value={workMode}
                onChange={(e) => setWorkMode(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              >
                <option value="">Any / Not specified</option>
                <option value="Onsite">Onsite</option>
                <option value="Hybrid">Hybrid</option>
                <option value="Remote">Remote</option>
              </select>
            </div>

            <div>
              <label htmlFor="currency" className="block text-sm font-medium text-slate-700">
                Currency <span className="text-xs font-normal text-slate-400">(optional)</span>
              </label>
              <select
                id="currency"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              >
                <option value="">Auto-detect from location</option>
                <option value="USD">USD ($)</option>
                <option value="INR">INR (₹)</option>
                <option value="GBP">GBP (£)</option>
                <option value="EUR">EUR (€)</option>
                <option value="CAD">CAD</option>
                <option value="AUD">AUD</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="additionalReq" className="block text-sm font-medium text-slate-700">
              Additional Hiring Requirements{" "}
              <span className="text-xs font-normal text-slate-400">(optional)</span>
            </label>
            <textarea
              id="additionalReq"
              rows={3}
              value={additionalRequirements}
              onChange={(e) => setAdditionalRequirements(e.target.value)}
              placeholder="Key domain constraints, must-have technologies, or team context..."
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
          </div>

          <div className="flex items-center justify-between pt-2">
            <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
              <Sparkles className="h-3.5 w-3.5 text-indigo-500" />
              Powered by LangGraph StateGraph &amp; Gemini tool calling
            </span>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
            >
              <Radar className="h-4 w-4" />
              {isSubmitting ? "Starting Agent..." : "Analyze Talent Market"}
            </button>
          </div>
        </form>
      )}

      {statusInfo && <ProgressTracker statusInfo={statusInfo} />}

      {statusInfo?.status === "awaiting_clarification" && threadId && (
        <ClarificationPanel
          threadId={threadId}
          questions={statusInfo.clarification_questions}
          isSubmitting={isSubmitting}
          onSubmitAnswers={onSubmitClarification}
        />
      )}

      {error && (
        <div className="flex items-start justify-between gap-4 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="h-5 w-5 shrink-0 text-rose-600 mt-0.5" />
            <div>
              <div className="font-semibold">Execution Error</div>
              <div className="mt-0.5">{error}</div>
            </div>
          </div>
          <button
            type="button"
            onClick={onReset}
            className="shrink-0 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
          >
            Try Again
          </button>
        </div>
      )}
    </div>
  );
};
