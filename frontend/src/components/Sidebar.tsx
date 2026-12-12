import React from "react";
import {
  BookmarkCheck,
  History,
  LayoutDashboard,
  PlusCircle,
  Settings,
} from "lucide-react";
import { HirelyticsLogo } from "./Logo";

export type NavTab = "dashboard" | "new" | "history" | "saved" | "settings";

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  savedCount: number;
}

const NAV_ITEMS: Array<{ id: NavTab; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "new", label: "New Market Analysis", icon: PlusCircle },
  { id: "history", label: "Analysis History", icon: History },
  { id: "saved", label: "Saved Reports", icon: BookmarkCheck },
  { id: "settings", label: "Settings", icon: Settings },
];

export const Sidebar: React.FC<SidebarProps> = ({ activeTab, onSelectTab, savedCount }) => {
  return (
    <aside className="flex w-64 shrink-0 flex-col bg-slate-900 text-slate-200 border-r border-slate-800">
      <div className="px-5 py-5 border-b border-slate-800">
        <HirelyticsLogo />
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1" aria-label="Primary navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelectTab(item.id)}
              className={`flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              <span className="flex items-center gap-3">
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </span>
              {item.id === "saved" && savedCount > 0 && (
                <span className="rounded-full bg-slate-800 px-2 py-0.5 text-xs font-semibold text-indigo-300">
                  {savedCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="border-t border-slate-800 px-5 py-4 text-xs text-slate-400">
        <div className="font-medium text-slate-300">LangGraph + Gemini</div>
        <div className="mt-0.5">Live Adzuna Market Intelligence</div>
      </div>
    </aside>
  );
};
