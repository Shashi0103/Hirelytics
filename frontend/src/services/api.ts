import axios from "axios";
import type {
  AnalysisStartResponse,
  AnalysisStatusResponse,
  AnalysisSummaryItem,
  HealthResponse,
  StartAnalysisPayload,
  TalentMarketBrief,
} from "../types/hirelytics";

const apiClient = axios.create({
  baseURL: "/api",
  timeout: 20000,
});

export async function getHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/health");
  return data;
}

export async function listAnalyses(): Promise<AnalysisSummaryItem[]> {
  const { data } = await apiClient.get<AnalysisSummaryItem[]>("/analyses");
  return data;
}

export async function startAnalysis(payload: StartAnalysisPayload): Promise<AnalysisStartResponse> {
  const { data } = await apiClient.post<AnalysisStartResponse>("/analysis/start", payload);
  return data;
}

export async function resumeAnalysis(
  threadId: string,
  answers: Record<string, string>
): Promise<AnalysisStartResponse> {
  const { data } = await apiClient.post<AnalysisStartResponse>("/analysis/resume", {
    thread_id: threadId,
    answers,
  });
  return data;
}

export async function getAnalysisStatus(threadId: string): Promise<AnalysisStatusResponse> {
  const { data } = await apiClient.get<AnalysisStatusResponse>(`/analysis/${threadId}/status`);
  return data;
}

export async function getAnalysisResult(threadId: string): Promise<TalentMarketBrief> {
  const { data } = await apiClient.get<{ thread_id: string; status: string; brief: TalentMarketBrief }>(
    `/analysis/${threadId}/result`
  );
  return data.brief;
}

export function getExportJsonUrl(threadId: string): string {
  return `/api/analysis/${threadId}/export/json`;
}

export function getExportMarkdownUrl(threadId: string): string {
  return `/api/analysis/${threadId}/export/markdown`;
}
