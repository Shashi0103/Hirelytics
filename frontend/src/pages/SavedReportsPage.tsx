import React from "react";
import { BookmarkCheck, Trash2 } from "lucide-react";
import type { SavedReportRecord } from "../types/hirelytics";
import { formatMoney, formatShortDate } from "../utils/formatters";

interface SavedReportsPageProps {
  savedReports: SavedReportRecord[];
  onOpenReport: (record: SavedReportRecord) => void;
  onRemoveReport: (threadId: string) => void;
}

export const SavedReportsPage: React.FC<SavedReportsPageProps> = ({
  savedReports,
  onOpenReport,
  onRemoveReport,
}) => {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Saved Reports</h1>
        <p className="mt-1 text-sm text-slate-600">
          Market Intelligence Briefs bookmarked locally in your browser for quick reference and export.
        </p>
      </div>

      {savedReports.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-200 bg-white p-12 text-center">
          <BookmarkCheck className="mx-auto h-8 w-8 text-slate-300" />
          <h3 className="mt-3 text-base font-semibold text-slate-900">No saved reports</h3>
          <p className="mt-1 text-sm text-slate-500">
            Click &ldquo;Save Report&rdquo; on any completed Talent Market Brief to store it here.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {savedReports.map((item) => {
            const req = item.brief.hiring_request;
            const comp = item.brief.compensation_analysis;
            return (
              <div
                key={item.thread_id}
                className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="text-base font-semibold text-slate-900">{req.role}</h3>
                      <p className="text-xs text-slate-500">{req.location}</p>
                    </div>
                    <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
                      {item.brief.hiring_outlook.category}
                    </span>
                  </div>

                  <p className="mt-3 text-xs leading-relaxed text-slate-600 line-clamp-3">
                    {item.brief.executive_summary}
                  </p>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs">
                  <div className="text-slate-500">
                    {item.brief.postings_analyzed} postings • Median{" "}
                    <span className="font-semibold text-slate-800">
                      {formatMoney(comp.median_salary, comp.currency)}
                    </span>{" "}
                    • {formatShortDate(item.saved_at)}
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onOpenReport(item)}
                      className="font-semibold text-indigo-600 hover:text-indigo-800"
                    >
                      Open
                    </button>
                    <button
                      type="button"
                      onClick={() => onRemoveReport(item.thread_id)}
                      className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      aria-label="Delete saved report"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
