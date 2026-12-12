import React from "react";
import { RefreshCw } from "lucide-react";
import type { AnalysisSummaryItem } from "../types/hirelytics";
import { formatMoney, formatShortDate } from "../utils/formatters";

interface HistoryPageProps {
  sessions: AnalysisSummaryItem[];
  onRefresh: () => void;
  onOpenThread: (threadId: string) => void;
}

export const HistoryPage: React.FC<HistoryPageProps> = ({
  sessions,
  onRefresh,
  onOpenThread,
}) => {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Analysis History</h1>
          <p className="mt-1 text-sm text-slate-600">
            Active and completed LangGraph threads tracked in the backend MemorySaver checkpointer.
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        {sessions.length === 0 ? (
          <div className="py-12 text-center text-sm text-slate-500">
            No backend analysis threads found in the current server session.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-semibold uppercase text-slate-500">
                  <th className="pb-3 pr-4">Thread ID</th>
                  <th className="pb-3 pr-4">Role</th>
                  <th className="pb-3 pr-4">Location</th>
                  <th className="pb-3 pr-4">Status</th>
                  <th className="pb-3 pr-4">Postings</th>
                  <th className="pb-3 pr-4">Median</th>
                  <th className="pb-3 pr-4">Outlook</th>
                  <th className="pb-3 pr-4">Updated</th>
                  <th className="pb-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sessions.map((s) => (
                  <tr key={s.thread_id} className="hover:bg-slate-50">
                    <td className="py-3 pr-4 font-mono text-xs text-slate-500">
                      {s.thread_id.slice(0, 8)}...
                    </td>
                    <td className="py-3 pr-4 font-semibold text-slate-900">{s.role}</td>
                    <td className="py-3 pr-4 text-slate-600">{s.location}</td>
                    <td className="py-3 pr-4">
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                        {s.status}
                      </span>
                    </td>
                    <td className="py-3 pr-4 text-slate-700">{s.postings_analyzed}</td>
                    <td className="py-3 pr-4 text-slate-700">
                      {formatMoney(s.median_salary, s.currency)}
                    </td>
                    <td className="py-3 pr-4 text-slate-700">{s.hiring_outlook || "—"}</td>
                    <td className="py-3 pr-4 text-slate-500">{formatShortDate(s.updated_at)}</td>
                    <td className="py-3 text-right">
                      <button
                        type="button"
                        onClick={() => onOpenThread(s.thread_id)}
                        className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
                      >
                        Open
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
