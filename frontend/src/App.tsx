import { useCallback, useEffect, useState } from "react";
import type { NavTab } from "./components/Sidebar";
import { useAnalysisRunner } from "./hooks/useAnalysisRunner";
import { AppLayout } from "./layouts/AppLayout";
import { DashboardPage } from "./pages/DashboardPage";
import { HistoryPage } from "./pages/HistoryPage";
import { NewAnalysisPage } from "./pages/NewAnalysisPage";
import { SavedReportsPage } from "./pages/SavedReportsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { getAnalysisResult, getAnalysisStatus, listAnalyses } from "./services/api";
import type {
  AnalysisSummaryItem,
  SavedReportRecord,
  TalentMarketBrief,
} from "./types/hirelytics";

const SAVED_STORAGE_KEY = "hirelytics_saved_reports_v1";

function loadSavedReports(): SavedReportRecord[] {
  try {
    const raw = localStorage.getItem(SAVED_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("dashboard");
  const [sessions, setSessions] = useState<AnalysisSummaryItem[]>([]);
  const [savedReports, setSavedReports] = useState<SavedReportRecord[]>(loadSavedReports);

  const refreshSessions = useCallback(async () => {
    try {
      const items = await listAnalyses();
      setSessions(items);
    } catch {
      // Backend may be offline during initial load; Settings page reports connectivity
    }
  }, []);

  const runner = useAnalysisRunner(() => {
    void refreshSessions();
  });

  useEffect(() => {
    void refreshSessions();
  }, [refreshSessions]);

  const persistSaved = (next: SavedReportRecord[]) => {
    setSavedReports(next);
    try {
      localStorage.setItem(SAVED_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota issues
    }
  };

  const handleToggleSave = (brief: TalentMarketBrief) => {
    const tid = brief.run_notes.thread_id;
    const exists = savedReports.some((r) => r.thread_id === tid);
    if (exists) {
      persistSaved(savedReports.filter((r) => r.thread_id !== tid));
    } else {
      persistSaved([
        { thread_id: tid, saved_at: new Date().toISOString(), brief },
        ...savedReports,
      ]);
    }
  };

  const handleRemoveSaved = (tid: string) => {
    persistSaved(savedReports.filter((r) => r.thread_id !== tid));
  };

  const handleOpenThread = async (tid: string) => {
    setActiveTab("new");
    try {
      const st = await getAnalysisStatus(tid);
      if (st.status === "completed" || st.status === "completed_with_warnings") {
        const res = await getAnalysisResult(tid);
        runner.setBrief(res);
      }
    } catch {
      // Ignore transient error
    }
  };

  const handleOpenSaved = (record: SavedReportRecord) => {
    runner.setBrief(record.brief);
    setActiveTab("new");
  };

  const handleStartNew = () => {
    runner.reset();
    setActiveTab("new");
  };

  const isCurrentBriefSaved = runner.brief
    ? savedReports.some((r) => r.thread_id === runner.brief?.run_notes.thread_id)
    : false;

  return (
    <AppLayout
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      savedCount={savedReports.length}
    >
      {activeTab === "dashboard" && (
        <DashboardPage
          sessions={sessions}
          savedReports={savedReports}
          onStartNew={handleStartNew}
          onOpenThread={(tid) => void handleOpenThread(tid)}
          onOpenSaved={handleOpenSaved}
        />
      )}

      {activeTab === "new" && (
        <NewAnalysisPage
          threadId={runner.threadId}
          statusInfo={runner.statusInfo}
          brief={runner.brief}
          error={runner.error}
          isSubmitting={runner.isSubmitting}
          isBriefSaved={isCurrentBriefSaved}
          onStart={runner.launch}
          onSubmitClarification={runner.submitClarification}
          onToggleSave={handleToggleSave}
          onReset={runner.reset}
        />
      )}

      {activeTab === "history" && (
        <HistoryPage
          sessions={sessions}
          onRefresh={() => void refreshSessions()}
          onOpenThread={(tid) => void handleOpenThread(tid)}
        />
      )}

      {activeTab === "saved" && (
        <SavedReportsPage
          savedReports={savedReports}
          onOpenReport={handleOpenSaved}
          onRemoveReport={handleRemoveSaved}
        />
      )}

      {activeTab === "settings" && <SettingsPage />}
    </AppLayout>
  );
}

export default App;
