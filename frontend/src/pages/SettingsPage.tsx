import React, { useEffect, useState } from "react";
import { CheckCircle2, RefreshCw, XCircle } from "lucide-react";
import { getHealth } from "../services/api";
import type { HealthResponse } from "../types/hirelytics";

export const SettingsPage: React.FC = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadHealth = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getHealth();
      setHealth(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Backend API unreachable.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadHealth();
  }, []);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Settings &amp; Diagnostics</h1>
          <p className="mt-1 text-sm text-slate-600">
            Backend integration readiness, LangGraph checkpointer status, and runtime configuration.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadHealth()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Re-check
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {error}
        </div>
      )}

      {health && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="rounded-lg border border-slate-200 p-4">
              <div className="text-xs font-semibold uppercase text-slate-500">Google Gemini LLM</div>
              <div className="mt-2 flex items-center gap-2 text-sm font-semibold">
                {health.gemini_configured ? (
                  <>
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    <span className="text-emerald-800">Configured ({health.gemini_model})</span>
                  </>
                ) : (
                  <>
                    <XCircle className="h-4 w-4 text-amber-600" />
                    <span className="text-amber-800">Missing GEMINI_API_KEY</span>
                  </>
                )}
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 p-4">
              <div className="text-xs font-semibold uppercase text-slate-500">Adzuna Jobs API</div>
              <div className="mt-2 flex items-center gap-2 text-sm font-semibold">
                {health.adzuna_configured ? (
                  <>
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    <span className="text-emerald-800">
                      Configured (Default: {health.adzuna_country.toUpperCase()})
                    </span>
                  </>
                ) : (
                  <>
                    <XCircle className="h-4 w-4 text-amber-600" />
                    <span className="text-amber-800">Missing ADZUNA_APP_ID / KEY</span>
                  </>
                )}
              </div>
            </div>
          </div>

          <div className="rounded-lg bg-slate-50 border border-slate-200 p-4 text-xs text-slate-700 space-y-1.5">
            <div>
              <strong>Checkpointer:</strong> {health.checkpointer}
            </div>
            <div>
              <strong>Target Postings:</strong> {health.details.target_posting_count} |{" "}
              <strong>Max Search Broadening Retries:</strong> {health.details.max_search_retries} |{" "}
              <strong>Batch Size Threshold:</strong> {health.details.batch_size}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
