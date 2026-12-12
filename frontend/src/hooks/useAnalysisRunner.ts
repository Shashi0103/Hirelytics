import { useCallback, useEffect, useRef, useState } from "react";
import {
  getAnalysisResult,
  getAnalysisStatus,
  resumeAnalysis,
  startAnalysis,
} from "../services/api";
import type {
  AnalysisStatusResponse,
  StartAnalysisPayload,
  TalentMarketBrief,
} from "../types/hirelytics";

export function useAnalysisRunner(onCompleted?: (brief: TalentMarketBrief) => void) {
  const [threadId, setThreadId] = useState<string | null>(null);
  const [statusInfo, setStatusInfo] = useState<AnalysisStatusResponse | null>(null);
  const [brief, setBrief] = useState<TalentMarketBrief | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const pollTimerRef = useRef<number | null>(null);

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current !== null) {
      window.clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  const pollOnce = useCallback(
    async (tid: string) => {
      try {
        const s = await getAnalysisStatus(tid);
        setStatusInfo(s);

        if (s.status === "awaiting_clarification") {
          stopPolling();
        } else if (s.status === "completed" || s.status === "completed_with_warnings") {
          stopPolling();
          const resultBrief = await getAnalysisResult(tid);
          setBrief(resultBrief);
          if (onCompleted) {
            onCompleted(resultBrief);
          }
        } else if (s.status === "failed") {
          stopPolling();
          setError(s.error_messages.join("; ") || "Analysis execution failed.");
        }
      } catch (err: unknown) {
        stopPolling();
        const msg = err instanceof Error ? err.message : "Failed to poll analysis status.";
        setError(msg);
      }
    },
    [onCompleted, stopPolling]
  );

  const beginPolling = useCallback(
    (tid: string) => {
      stopPolling();
      void pollOnce(tid);
      pollTimerRef.current = window.setInterval(() => {
        void pollOnce(tid);
      }, 750);
    },
    [pollOnce, stopPolling]
  );

  const launch = useCallback(
    async (payload: StartAnalysisPayload) => {
      setError(null);
      setBrief(null);
      setIsSubmitting(true);
      try {
        const started = await startAnalysis(payload);
        setThreadId(started.thread_id);
        setStatusInfo({
          thread_id: started.thread_id,
          status: "running",
          current_stage: started.current_stage,
          completed_stages: [],
          clarification_needed: false,
          clarification_questions: [],
          postings_retrieved: 0,
          unique_postings: 0,
          retry_count: 0,
          error_messages: [],
          role: payload.role,
          location: payload.location,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        });
        beginPolling(started.thread_id);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : "Failed to start analysis.";
        setError(msg);
      } finally {
        setIsSubmitting(false);
      }
    },
    [beginPolling]
  );

  const submitClarification = useCallback(
    async (answers: Record<string, string>) => {
      if (!threadId) return;
      setError(null);
      setIsSubmitting(true);
      try {
        await resumeAnalysis(threadId, answers);
        beginPolling(threadId);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : "Failed to resume analysis.";
        setError(msg);
      } finally {
        setIsSubmitting(false);
      }
    },
    [beginPolling, threadId]
  );

  const reset = useCallback(() => {
    stopPolling();
    setThreadId(null);
    setStatusInfo(null);
    setBrief(null);
    setError(null);
  }, [stopPolling]);

  useEffect(() => {
    return () => stopPolling();
  }, [stopPolling]);

  return {
    threadId,
    statusInfo,
    brief,
    error,
    isSubmitting,
    launch,
    submitClarification,
    reset,
    setBrief,
  };
}
