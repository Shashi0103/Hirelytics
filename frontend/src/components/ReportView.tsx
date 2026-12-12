import React, { useState } from "react";
import {
  AlertTriangle,
  Bookmark,
  BookmarkCheck,
  Briefcase,
  Building2,
  CalendarClock,
  CheckCircle2,
  Database,
  DollarSign,
  ExternalLink,
  FileJson,
  FileText,
  Info,
  PlusCircle,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ConfidenceLevel, OutlookCategory, TalentMarketBrief } from "../types/hirelytics";
import { downloadBlobFile, formatMoney } from "../utils/formatters";
import { SourcesModal } from "./SourcesModal";

interface ReportViewProps {
  brief: TalentMarketBrief;
  isSaved: boolean;
  onToggleSave: (brief: TalentMarketBrief) => void;
  onStartNew: () => void;
}

const CONFIDENCE_STYLES: Record<ConfidenceLevel, string> = {
  High: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Medium: "bg-amber-50 text-amber-700 border-amber-200",
  Low: "bg-slate-100 text-slate-700 border-slate-200",
};

const OUTLOOK_STYLES: Record<OutlookCategory, { badge: string; border: string }> = {
  Favourable: {
    badge: "bg-emerald-100 text-emerald-800 border-emerald-200",
    border: "border-l-emerald-500",
  },
  Competitive: {
    badge: "bg-indigo-100 text-indigo-800 border-indigo-200",
    border: "border-l-indigo-600",
  },
  "Hard to fill": {
    badge: "bg-rose-100 text-rose-800 border-rose-200",
    border: "border-l-rose-500",
  },
};

export const ReportView: React.FC<ReportViewProps> = ({
  brief,
  isSaved,
  onToggleSave,
  onStartNew,
}) => {
  const [sourcesOpen, setSourcesOpen] = useState(false);

  const req = brief.hiring_request;
  const dem = brief.demand_analysis;
  const comp = brief.compensation_analysis;
  const outlook = brief.hiring_outlook;
  const rec = brief.recommendations;
  const notes = brief.run_notes;

  const compChartData = [
    { label: "Min", value: comp.minimum_salary ?? 0, fill: "#94A3B8" },
    { label: "Q1 (25th)", value: comp.q1_salary ?? 0, fill: "#6366F1" },
    { label: "Median", value: comp.median_salary ?? 0, fill: "#4F46E5" },
    { label: "Q3 (75th)", value: comp.q3_salary ?? 0, fill: "#7C3AED" },
    { label: "Max", value: comp.maximum_salary ?? 0, fill: "#334155" },
  ].filter((d) => d.value > 0);

  const skillsChartData = brief.skills.slice(0, 12).map((s) => ({
    skill: s.skill,
    count: s.posting_count,
    percentage: s.percentage,
    confidence: s.confidence,
  }));

  const handleDownloadJson = () => {
    downloadBlobFile(
      JSON.stringify(brief, null, 2),
      `hirelytics-brief-${notes.thread_id.slice(0, 8)}.json`,
      "application/json"
    );
  };

  const handleDownloadMarkdown = () => {
    downloadBlobFile(
      brief.markdown_report || "",
      `hirelytics-brief-${notes.thread_id.slice(0, 8)}.md`,
      "text/markdown;charset=utf-8"
    );
  };

  const outlookStyle = OUTLOOK_STYLES[outlook.category] || OUTLOOK_STYLES.Competitive;

  return (
    <div className="space-y-6">
      {/* Header & Functional Actions */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 border border-indigo-200">
                <ShieldCheck className="h-3.5 w-3.5" />
                Talent Market Brief
              </span>
              <span className="text-xs text-slate-400 font-mono">
                Thread {notes.thread_id.slice(0, 8)}
              </span>
            </div>
            <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
              {req.role} — {req.location}
            </h1>
            <div className="mt-1 flex flex-wrap gap-3 text-xs text-slate-500">
              {req.seniority && <span>Seniority: {req.seniority}</span>}
              {req.experience && <span>Experience: {req.experience}</span>}
              {req.work_mode && <span>Work Mode: {req.work_mode}</span>}
              <span>Currency: {comp.currency}</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleDownloadJson}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <FileJson className="h-4 w-4 text-indigo-600" />
              Download JSON
            </button>
            <button
              type="button"
              onClick={handleDownloadMarkdown}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <FileText className="h-4 w-4 text-violet-600" />
              Download Markdown
            </button>
            <button
              type="button"
              onClick={() => setSourcesOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Database className="h-4 w-4 text-slate-600" />
              View Sources ({brief.source_postings.length})
            </button>
            <button
              type="button"
              onClick={() => onToggleSave(brief)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold ${
                isSaved
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {isSaved ? <BookmarkCheck className="h-4 w-4" /> : <Bookmark className="h-4 w-4" />}
              {isSaved ? "Saved" : "Save Report"}
            </button>
            <button
              type="button"
              onClick={onStartNew}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <PlusCircle className="h-4 w-4" />
              Start New Analysis
            </button>
          </div>
        </div>

        {/* Executive Summary */}
        <div className="mt-5 rounded-lg border border-slate-200 bg-slate-50 p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Executive Summary
          </h2>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-800">{brief.executive_summary}</p>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Total Relevant Postings</span>
            <Briefcase className="h-4 w-4 text-indigo-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{dem.total_unique_postings}</div>
          <div className="mt-1 text-xs text-slate-500">
            Deduplicated from {notes.raw_postings_retrieved} raw results
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Recent Postings (7d / 30d)</span>
            <CalendarClock className="h-4 w-4 text-violet-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {dem.posted_last_7_days}{" "}
            <span className="text-base font-medium text-slate-400">/ {dem.posted_last_30_days}</span>
          </div>
          <div className="mt-1 text-xs text-slate-500">Active ads in last 7 / 30 days</div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Median Annual Salary</span>
            <DollarSign className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {formatMoney(comp.median_salary, comp.currency)}
          </div>
          <div className="mt-1 text-xs text-slate-500">
            Middle 50%: {formatMoney(comp.middle_50_low, comp.currency)} –{" "}
            {formatMoney(comp.middle_50_high, comp.currency)}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Salary Disclosure Rate</span>
            <Info className="h-4 w-4 text-slate-500" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {comp.salary_disclosure_pct.toFixed(1)}%
          </div>
          <div className="mt-1 text-xs text-slate-500">
            {comp.salary_disclosing_postings} of {comp.total_postings} postings disclosed pay
          </div>
        </div>
      </div>

      {/* Hiring Outlook Banner */}
      <div className={`rounded-xl border border-slate-200 border-l-4 ${outlookStyle.border} bg-white p-5 shadow-sm`}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className={`rounded-full border px-3 py-1 text-xs font-bold ${outlookStyle.badge}`}>
              Hiring Outlook: {outlook.category}
            </span>
            <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${CONFIDENCE_STYLES[outlook.confidence]}`}>
              Confidence: {outlook.confidence}
            </span>
          </div>
        </div>
        <p className="mt-2.5 text-sm font-medium text-slate-900">{outlook.one_line_reason}</p>
        <p className="mt-1 text-xs text-slate-500">{outlook.proxy_disclaimer}</p>
      </div>

      {/* Compensation & Skills Demand Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Compensation */}
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Compensation Distribution ({comp.currency}, {comp.period})
              </h3>
              <p className="text-xs text-slate-500">
                Min, Middle 50% Band (Q1–Q3), Median, and Max across disclosing postings
              </p>
            </div>
          </div>

          {compChartData.length > 0 ? (
            <>
              <div className="mt-4 h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={compChartData} margin={{ top: 10, right: 16, left: 10, bottom: 5 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="label" tick={{ fontSize: 12, fill: "#475569" }} />
                    <YAxis
                      tick={{ fontSize: 11, fill: "#475569" }}
                      tickFormatter={(val: number) =>
                        val >= 1000 ? `${Math.round(val / 1000)}k` : String(val)
                      }
                    />
                    <Tooltip
                      formatter={(value: number) => [formatMoney(value, comp.currency), "Annualized"]}
                    />
                    <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                      {compChartData.map((entry) => (
                        <Cell key={entry.label} fill={entry.fill} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-3 rounded-lg bg-indigo-50/70 border border-indigo-100 px-3.5 py-2.5 text-xs text-indigo-950">
                <strong>Middle 50% Band (Q1–Q3):</strong>{" "}
                {formatMoney(comp.middle_50_low, comp.currency)} –{" "}
                {formatMoney(comp.middle_50_high, comp.currency)}
              </div>
            </>
          ) : (
            <div className="mt-6 rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
              No comparable {comp.currency} salary disclosures were found in this dataset.
            </div>
          )}

          {comp.normalization_notes.length > 0 && (
            <ul className="mt-3 space-y-1 text-xs text-slate-500">
              {comp.normalization_notes.map((n, i) => (
                <li key={i}>• {n}</li>
              ))}
            </ul>
          )}
        </div>

        {/* Skills Demand */}
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div>
            <h3 className="text-base font-semibold text-slate-900">Top Requested Skills</h3>
            <p className="text-xs text-slate-500">
              Normalized skills extracted per unique posting (counted once per posting)
            </p>
          </div>

          {skillsChartData.length > 0 ? (
            <div className="mt-4 h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={skillsChartData}
                  layout="vertical"
                  margin={{ top: 5, right: 24, left: 20, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} />
                  <XAxis type="number" tick={{ fontSize: 11, fill: "#475569" }} />
                  <YAxis
                    dataKey="skill"
                    type="category"
                    width={110}
                    tick={{ fontSize: 12, fill: "#1E293B" }}
                  />
                  <Tooltip
                    formatter={(val: number, _name: string, props: { payload?: { percentage?: number } }) => [
                      `${val} postings (${props?.payload?.percentage ?? 0}%)`,
                      "Demand",
                    ]}
                  />
                  <Bar dataKey="count" fill="#4F46E5" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="mt-6 rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
              No skills could be extracted from the available postings.
            </div>
          )}
        </div>
      </div>

      {/* Top Hiring Employers & Recommendations */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Employers */}
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-indigo-600" />
            <h3 className="text-base font-semibold text-slate-900">Top Hiring Employers</h3>
          </div>
          {brief.top_employers.length > 0 ? (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs font-semibold uppercase text-slate-500">
                    <th className="pb-2">Employer</th>
                    <th className="pb-2 text-right">Postings</th>
                    <th className="pb-2 text-right">Share</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {brief.top_employers.map((emp) => (
                    <tr key={emp.company}>
                      <td className="py-2.5 font-medium text-slate-800">{emp.company}</td>
                      <td className="py-2.5 text-right text-slate-700">{emp.posting_count}</td>
                      <td className="py-2.5 text-right text-slate-500">{emp.share_pct.toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="mt-4 text-sm text-slate-500">No employer records available.</p>
          )}
        </div>

        {/* Recommendations */}
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-violet-600" />
            <h3 className="text-base font-semibold text-slate-900">Hiring Recommendations</h3>
          </div>

          <dl className="mt-4 space-y-3 text-sm">
            <div className="rounded-lg bg-slate-50 p-3 border border-slate-100">
              <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Suggested Job Title
              </dt>
              <dd className="mt-1 font-semibold text-slate-900">{rec.suggested_job_title}</dd>
            </div>
            <div className="rounded-lg bg-slate-50 p-3 border border-slate-100">
              <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Suggested Salary Band
              </dt>
              <dd className="mt-1 font-semibold text-indigo-700">{rec.suggested_salary_band}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Top Skills to Prioritize
              </dt>
              <dd className="mt-1.5 flex flex-wrap gap-1.5">
                {rec.top_skills_to_prioritize.length > 0 ? (
                  rec.top_skills_to_prioritize.map((sk) => (
                    <span
                      key={sk}
                      className="rounded-md bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-800 border border-indigo-100"
                    >
                      {sk}
                    </span>
                  ))
                ) : (
                  <span className="text-xs text-slate-400">N/A</span>
                )}
              </dd>
            </div>
            {rec.sourcing_strategy && (
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Sourcing Strategy
                </dt>
                <dd className="mt-1 text-slate-700">{rec.sourcing_strategy}</dd>
              </div>
            )}
          </dl>
        </div>
      </div>

      {/* Market Insights with Confidence */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900">Evidence-Backed Market Insights</h3>
        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
          {brief.market_insights.map((insight, idx) => (
            <div key={idx} className="rounded-lg border border-slate-200 p-4 bg-slate-50/50">
              <div className="flex items-center justify-between gap-2">
                <h4 className="text-sm font-semibold text-slate-900">{insight.title}</h4>
                <span
                  className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${CONFIDENCE_STYLES[insight.confidence]}`}
                >
                  {insight.confidence} ({insight.supporting_postings_count} postings)
                </span>
              </div>
              <p className="mt-2 text-sm text-slate-700">{insight.description}</p>
              <p className="mt-2 text-xs text-slate-500">
                <strong>Evidence:</strong> {insight.supporting_evidence}
              </p>
              {insight.source_references.length > 0 && (
                <p className="mt-1 text-[11px] text-slate-400">
                  Refs: {insight.source_references.slice(0, 4).join(", ")}
                </p>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Source Postings Preview */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-base font-semibold text-slate-900">Sample Evidence Postings</h3>
            <p className="text-xs text-slate-500">
              Direct postings retrieved from Adzuna supporting this brief
            </p>
          </div>
          <button
            type="button"
            onClick={() => setSourcesOpen(true)}
            className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
          >
            View All ({brief.source_postings.length})
          </button>
        </div>

        {brief.source_postings.length > 0 ? (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-semibold uppercase text-slate-500">
                  <th className="pb-2 pr-4">Title</th>
                  <th className="pb-2 pr-4">Employer</th>
                  <th className="pb-2 pr-4">Location</th>
                  <th className="pb-2 pr-4">Posted</th>
                  <th className="pb-2 pr-4">Salary</th>
                  <th className="pb-2">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {brief.source_postings.slice(0, 8).map((job) => {
                  const curr = job.currency || comp.currency;
                  return (
                    <tr key={job.id}>
                      <td className="py-2.5 pr-4 font-medium text-slate-900">{job.title}</td>
                      <td className="py-2.5 pr-4 text-slate-700">{job.company}</td>
                      <td className="py-2.5 pr-4 text-slate-600">{job.location}</td>
                      <td className="py-2.5 pr-4 text-slate-500">{job.posted_date || "N/A"}</td>
                      <td className="py-2.5 pr-4 text-slate-700">
                        {job.salary_min || job.salary_max
                          ? `${formatMoney(job.salary_min, curr)}–${formatMoney(job.salary_max, curr)}`
                          : "Not disclosed"}
                      </td>
                      <td className="py-2.5">
                        {job.source_url ? (
                          <a
                            href={job.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-indigo-600 hover:text-indigo-800 text-xs font-semibold"
                          >
                            Open <ExternalLink className="h-3 w-3" />
                          </a>
                        ) : (
                          <span className="text-xs text-slate-400">N/A</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="mt-4 text-sm text-slate-500">No postings returned in this run.</p>
        )}
      </div>

      {/* Run Notes, Q&A, Assumptions & Limitations */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900">Run Notes & Transparency</h3>

        <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4 text-xs">
          <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
            <span className="text-slate-500 block">Raw Retrieved</span>
            <span className="mt-1 text-base font-bold text-slate-900">{notes.raw_postings_retrieved}</span>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
            <span className="text-slate-500 block">Unique Analyzed</span>
            <span className="mt-1 text-base font-bold text-slate-900">{notes.unique_postings_analyzed}</span>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
            <span className="text-slate-500 block">Search Retries</span>
            <span className="mt-1 text-base font-bold text-slate-900">{notes.retry_count} / 2</span>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
            <span className="text-slate-500 block">Batch Processing</span>
            <span className="mt-1 text-base font-bold text-slate-900">
              {notes.batch_processing_used ? `Yes (${notes.batch_count})` : "Standard"}
            </span>
          </div>
        </div>

        {brief.qa_history.length > 0 && (
          <div className="mt-5">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Clarification Questions & Answers
            </h4>
            <div className="mt-2 space-y-2">
              {brief.qa_history.map((qa) => (
                <div key={qa.question_id} className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs">
                  <div className="font-semibold text-slate-800">{qa.question}</div>
                  <div className="mt-0.5 text-indigo-700 font-medium">Answer: {qa.answer}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
          <div>
            <h4 className="font-semibold uppercase tracking-wider text-slate-500">Search Queries Executed</h4>
            <ul className="mt-2 space-y-1 text-slate-600">
              {notes.search_queries_executed.length > 0 ? (
                notes.search_queries_executed.map((q, i) => (
                  <li key={i} className="font-mono text-[11px]">
                    • {q}
                  </li>
                ))
              ) : (
                <li className="text-slate-400">None executed</li>
              )}
            </ul>
          </div>

          <div>
            <h4 className="font-semibold uppercase tracking-wider text-slate-500">Assumptions</h4>
            <ul className="mt-2 space-y-1 text-slate-600">
              {brief.assumptions.length > 0 ? (
                brief.assumptions.map((a, i) => (
                  <li key={i} className="flex items-start gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-indigo-500 mt-0.5" />
                    <span>{a}</span>
                  </li>
                ))
              ) : (
                <li className="text-slate-400">No implicit assumptions required.</li>
              )}
            </ul>
          </div>
        </div>

        {(brief.limitations.length > 0 || notes.errors.length > 0) && (
          <div className="mt-5 rounded-lg border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-950">
            <div className="flex items-center gap-1.5 font-semibold">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              Limitations & Operational Notices
            </div>
            <ul className="mt-2 space-y-1">
              {brief.limitations.map((lim, i) => (
                <li key={`lim-${i}`}>• {lim}</li>
              ))}
              {notes.errors.map((err, i) => (
                <li key={`err-${i}`} className="text-rose-800">
                  • Error: {err}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <SourcesModal
        open={sourcesOpen}
        onClose={() => setSourcesOpen(false)}
        postings={brief.source_postings}
        defaultCurrency={comp.currency}
      />
    </div>
  );
};
