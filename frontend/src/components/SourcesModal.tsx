import React from "react";
import { ExternalLink, X } from "lucide-react";
import type { JobPosting } from "../types/hirelytics";
import { formatMoney } from "../utils/formatters";

interface SourcesModalProps {
  open: boolean;
  onClose: () => void;
  postings: JobPosting[];
  defaultCurrency: string;
}

export const SourcesModal: React.FC<SourcesModalProps> = ({
  open,
  onClose,
  postings,
  defaultCurrency,
}) => {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
      <div className="flex max-h-[85vh] w-full max-w-5xl flex-col rounded-xl bg-white shadow-xl border border-slate-200">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h3 className="text-lg font-semibold text-slate-900">
              Source Job Postings ({postings.length} shown)
            </h3>
            <p className="text-xs text-slate-500">
              Evidence dataset retrieved from Adzuna Jobs API and deduplicated for this brief.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close source postings"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-auto p-6">
          {postings.length === 0 ? (
            <div className="py-10 text-center text-sm text-slate-500">
              No source postings were captured for this run.
            </div>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <th className="pb-3 pr-4">Job Title</th>
                  <th className="pb-3 pr-4">Employer</th>
                  <th className="pb-3 pr-4">Location</th>
                  <th className="pb-3 pr-4">Posted</th>
                  <th className="pb-3 pr-4">Salary</th>
                  <th className="pb-3">Link</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {postings.map((job) => {
                  const curr = job.currency || defaultCurrency;
                  const salaryStr =
                    job.salary_min || job.salary_max
                      ? `${formatMoney(job.salary_min, curr)} – ${formatMoney(job.salary_max, curr)} (${job.period})`
                      : "Not disclosed";
                  return (
                    <tr key={job.id} className="hover:bg-slate-50">
                      <td className="py-3 pr-4 font-medium text-slate-900">{job.title}</td>
                      <td className="py-3 pr-4 text-slate-700">{job.company}</td>
                      <td className="py-3 pr-4 text-slate-600">{job.location}</td>
                      <td className="py-3 pr-4 text-slate-500 whitespace-nowrap">
                        {job.posted_date || "N/A"}
                      </td>
                      <td className="py-3 pr-4 text-slate-700 whitespace-nowrap">{salaryStr}</td>
                      <td className="py-3">
                        {job.source_url ? (
                          <a
                            href={job.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-indigo-600 hover:text-indigo-800 font-medium"
                          >
                            View <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        ) : (
                          <span className="text-slate-400">N/A</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
};
