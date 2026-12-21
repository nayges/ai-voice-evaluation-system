import { useState } from "react";
import { Activity, BarChart3, Cpu, Database, Scale, AudioWaveform } from "lucide-react";
import OverviewPage from "./pages/OverviewPage";
import ArenaPage from "./pages/ArenaPage";
import DatasetsPage from "./pages/DatasetsPage";
import RunsPage from "./pages/RunsPage";
import ModelsPage from "./pages/ModelsPage";

type TabId = "overview" | "arena" | "datasets" | "runs" | "models";

const NAV_ITEMS: { id: TabId; label: string; icon: typeof BarChart3 }[] = [
  { id: "overview", label: "Overview & Leaderboard", icon: BarChart3 },
  { id: "arena", label: "Blind A/B Arena", icon: Scale },
  { id: "datasets", label: "Datasets & Samples", icon: Database },
  { id: "runs", label: "Runs & Regression Diff", icon: Activity },
  { id: "models", label: "Models Registry", icon: Cpu },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<TabId>("overview");

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">
        <div className="flex items-center gap-2.5 border-b border-slate-100 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <AudioWaveform className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold leading-tight text-slate-900">VoiceEval</div>
            <div className="text-[11px] font-medium text-slate-500">Multilingual Speech QA</div>
          </div>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                data-testid={`nav-${item.id}`}
                onClick={() => setActiveTab(item.id)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition ${
                  active
                    ? "bg-indigo-50 text-indigo-700"
                    : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </button>
            );
          })}
        </nav>
        <div className="border-t border-slate-100 px-5 py-3 text-[11px] text-slate-400">
          EN · FR-CA · FA Benchmarks
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col">
        {/* Mobile Nav */}
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          <div className="flex items-center gap-2 font-bold text-slate-900">
            <AudioWaveform className="h-5 w-5 text-indigo-600" />
            VoiceEval
          </div>
          <div className="flex flex-wrap gap-1">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={`rounded-md px-2.5 py-1 text-xs font-semibold ${
                  activeTab === item.id ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-700"
                }`}
              >
                {item.label.split(" ")[0]}
              </button>
            ))}
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-5 sm:p-8">
          {activeTab === "overview" && <OverviewPage />}
          {activeTab === "arena" && <ArenaPage />}
          {activeTab === "datasets" && <DatasetsPage />}
          {activeTab === "runs" && <RunsPage />}
          {activeTab === "models" && <ModelsPage />}
        </main>
      </div>
    </div>
  );
}
