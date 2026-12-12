import React from "react";
import { CheckCircle2, Circle, Loader2, PauseCircle } from "lucide-react";
import type { AnalysisStatusResponse } from "../types/hirelytics";

const ORDERED_STAGES = [
  "Understanding request",
  "Checking request clarity",
  "Planning searches",
  "Retrieving jobs",
  "Removing duplicates",
  "Analyzing salaries",
  "Extracting skills",
  "Evaluating hiring difficulty",
  "Generating report",
];

interface ProgressTrackerProps {
  statusInfo: AnalysisStatusResponse;
}

export const ProgressTracker: React.FC<ProgressTrackerProps> = ({ statusInfo }) => {
  const completedSet = new Set(statusInfo.completed_stages);
  const isPaused = statusInfo.status === "awaiting_clarification";
  const isDone = statusInfo.status === "completed" || statusInfo.status === "completed_with_warnings";

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-4">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
            LangGraph Execution Thread
          </span>
          <h2 className="mt-1 text-lg font-semibold text-slate-900">
            {statusInfo.role} — {statusInfo.location}
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 font-mono">Thread ID: {statusInfo.thread_id}</p>
        </div>

        <div className="flex items-center gap-4 text-xs text-slate-600">
          <div className="rounded-lg bg-slate-50 px-3 py-2 border border-slate-200">
            <span className="text-slate-400 block">Retrieved</span>
            <span className="font-semibold text-slate-900">{statusInfo.postings_retrieved}</span>
          </div>
          <div className="rounded-lg bg-slate-50 px-3 py-2 border border-slate-200">
            <span className="text-slate-400 block">Unique</span>
            <span className="font-semibold text-slate-900">{statusInfo.unique_postings}</span>
          </div>
          <div className="rounded-lg bg-slate-50 px-3 py-2 border border-slate-200">
            <span className="text-slate-400 block">Retries</span>
            <span className="font-semibold text-slate-900">{statusInfo.retry_count} / 2</span>
          </div>
        </div>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
        {ORDERED_STAGES.map((stage) => {
          const completed = isDone || completedSet.has(stage);
          const isCurrent = !completed && statusInfo.current_stage === stage;

          return (
            <div
              key={stage}
              className={`flex items-center gap-2.5 rounded-lg border px-3 py-2.5 text-sm ${
                completed
                  ? "border-emerald-200 bg-emerald-50/60 text-emerald-900"
                  : isCurrent
                  ? isPaused
                    ? "border-amber-300 bg-amber-50 text-amber-900"
                    : "border-indigo-300 bg-indigo-50 text-indigo-900"
                  : "border-slate-200 bg-slate-50/50 text-slate-400"
              }`}
            >
              {completed ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
              ) : isCurrent ? (
                isPaused ? (
                  <PauseCircle className="h-4 w-4 shrink-0 text-amber-600" />
                ) : (
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin text-indigo-600" />
                )
              ) : (
                <Circle className="h-4 w-4 shrink-0 text-slate-300" />
              )}
              <span className="font-medium truncate">{stage}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
