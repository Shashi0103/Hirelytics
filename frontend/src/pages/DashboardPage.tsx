import React from "react";
import {
  Activity,
  ArrowRight,
  BarChart3,
  Briefcase,
  DollarSign,
  FileSearch,
  PlusCircle,
} from "lucide-react";
import type { AnalysisSummaryItem, SavedReportRecord } from "../types/hirelytics";
import { formatMoney, formatShortDate } from "../utils/formatters";

interface DashboardPageProps {
  sessions: AnalysisSummaryItem[];
  savedReports: SavedReportRecord[];
  onStartNew: () => void;
  onOpenThread: (threadId: string) => void;
  onOpenSaved: (report: SavedReportRecord) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({
  sessions,
  savedReports,
  onStartNew,
  onOpenThread,
  onOpenSaved,
}) => {
  const completedSessions = sessions.filter(
    (s) => s.status === "completed" || s.status === "completed_with_warnings"
  );

  // Combine completed backend sessions and saved reports without fabricating metrics
  const totalAnalyses = Math.max(completedSessions.length, savedReports.length);
  const totalPostings =
    completedSessions.length > 0
      ? completedSessions.reduce((acc, s) => acc + (s.postings_analyzed || 0), 0)
      : savedReports.reduce((acc, r) => acc + (r.brief.postings_analyzed || 0), 0);

  // Average discovered salary only across comparable currency runs (most frequent currency)
  const salaryEntries: Array<{ salary: number; currency: string }> =
    completedSessions.length > 0
      ? completedSessions
          .filter((s) => s.median_salary !== null && s.median_salary > 0)
          .map((s) => ({ salary: s.median_salary as number, currency: s.currency || "USD" }))
      : savedReports
          .filter((r) => r.brief.compensation_analysis.median_salary !== null)
          .map((r) => ({
            salary: r.brief.compensation_analysis.median_salary as number,
            currency: r.brief.compensation_analysis.currency || "USD",
          }));

  let avgSalaryDisplay = "No comparable data";
  if (salaryEntries.length > 0) {
    const counts = new Map<string, number>();
    salaryEntries.forEach((e) => counts.set(e.currency, (counts.get(e.currency) || 0) + 1));
    const dominantCurr = Array.from(counts.entries()).sort((a, b) => b[1] - a[1])[0][0];
    const comparable = salaryEntries.filter((e) => e.currency === dominantCurr);
    const avg = comparable.reduce((acc, e) => acc + e.salary, 0) / comparable.length;
    avgSalaryDisplay = `${formatMoney(avg, dominantCurr)} (${dominantCurr})`;
  }

  // Most analyzed job category
  const roles =
    sessions.length > 0
      ? sessions.map((s) => s.role).filter(Boolean)
      : savedReports.map((r) => r.brief.hiring_request.role).filter(Boolean);
  let topRole = "None yet";
  if (roles.length > 0) {
    const roleCounts = new Map<string, number>();
    roles.forEach((r) => roleCounts.set(r, (roleCounts.get(r) || 0) + 1));
    topRole = Array.from(roleCounts.entries()).sort((a, b) => b[1] - a[1])[0][0];
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Talent Market Intelligence Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Evidence-backed market demand, compensation benchmarks, and skill insights powered by LangGraph &amp; Gemini.
          </p>
        </div>
        <button
          type="button"
          onClick={onStartNew}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
        >
          <PlusCircle className="h-4 w-4" />
          New Market Analysis
        </button>
      </div>

      {/* Real Application Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Total Analyses Performed</span>
            <Activity className="h-4 w-4 text-indigo-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{totalAnalyses}</div>
          <div className="mt-1 text-xs text-slate-500">Completed briefs in current workspace</div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Unique Postings Analyzed</span>
            <Briefcase className="h-4 w-4 text-violet-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{totalPostings}</div>
          <div className="mt-1 text-xs text-slate-500">Deduplicated live market records</div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Avg. Discovered Median Salary</span>
            <DollarSign className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{avgSalaryDisplay}</div>
          <div className="mt-1 text-xs text-slate-500">Comparable currency runs only</div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Most Analyzed Role</span>
            <BarChart3 className="h-4 w-4 text-slate-700" />
          </div>
          <div className="mt-2 text-xl font-bold text-slate-900 truncate" title={topRole}>
            {topRole}
          </div>
          <div className="mt-1 text-xs text-slate-500">Top requested talent category</div>
        </div>
      </div>

      {/* Recent Analyses or Empty State */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">Recent Market Analyses</h2>

        {sessions.length === 0 && savedReports.length === 0 ? (
          <div className="mt-6 flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/50 px-6 py-12 text-center">
            <div className="rounded-full bg-indigo-50 p-3 text-indigo-600">
              <FileSearch className="h-6 w-6" />
            </div>
            <h3 className="mt-3 text-base font-semibold text-slate-900">No market analyses yet</h3>
            <p className="mt-1 max-w-md text-sm text-slate-600">
              Launch a new market analysis with a role and location (or an underspecified request like{" "}
              <span className="font-medium">&ldquo;Engineer, Texas&rdquo;</span> to see human-in-the-loop clarification).
            </p>
            <button
              type="button"
              onClick={onStartNew}
              className="mt-4 inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
            >
              Start First Analysis
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-semibold uppercase text-slate-500">
                  <th className="pb-2.5 pr-4">Role</th>
                  <th className="pb-2.5 pr-4">Location</th>
                  <th className="pb-2.5 pr-4">Status</th>
                  <th className="pb-2.5 pr-4">Postings</th>
                  <th className="pb-2.5 pr-4">Median Salary</th>
                  <th className="pb-2.5 pr-4">Updated</th>
                  <th className="pb-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sessions.length > 0
                  ? sessions.map((item) => (
                      <tr key={item.thread_id} className="hover:bg-slate-50">
                        <td className="py-3 pr-4 font-semibold text-slate-900">{item.role}</td>
                        <td className="py-3 pr-4 text-slate-600">{item.location}</td>
                        <td className="py-3 pr-4">
                          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                            {item.status}
                          </span>
                        </td>
                        <td className="py-3 pr-4 text-slate-700">{item.postings_analyzed}</td>
                        <td className="py-3 pr-4 text-slate-700">
                          {formatMoney(item.median_salary, item.currency)}
                        </td>
                        <td className="py-3 pr-4 text-slate-500">{formatShortDate(item.updated_at)}</td>
                        <td className="py-3 text-right">
                          <button
                            type="button"
                            onClick={() => onOpenThread(item.thread_id)}
                            className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
                          >
                            View Brief
                          </button>
                        </td>
                      </tr>
                    ))
                  : savedReports.map((rep) => (
                      <tr key={rep.thread_id} className="hover:bg-slate-50">
                        <td className="py-3 pr-4 font-semibold text-slate-900">
                          {rep.brief.hiring_request.role}
                        </td>
                        <td className="py-3 pr-4 text-slate-600">
                          {rep.brief.hiring_request.location}
                        </td>
                        <td className="py-3 pr-4">
                          <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                            saved
                          </span>
                        </td>
                        <td className="py-3 pr-4 text-slate-700">{rep.brief.postings_analyzed}</td>
                        <td className="py-3 pr-4 text-slate-700">
                          {formatMoney(
                            rep.brief.compensation_analysis.median_salary,
                            rep.brief.compensation_analysis.currency
                          )}
                        </td>
                        <td className="py-3 pr-4 text-slate-500">{formatShortDate(rep.saved_at)}</td>
                        <td className="py-3 text-right">
                          <button
                            type="button"
                            onClick={() => onOpenSaved(rep)}
                            className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
                          >
                            Open Saved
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
