import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { Award, Download, Gauge, Layers, ShieldCheck } from "lucide-react";
import { api, OverviewData } from "../api/client";

const COLORS = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6"];

export default function OverviewPage() {
  const [data, setData] = useState<OverviewData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getOverview().then(setData).catch((e) => setError(String(e)));
  }, []);

  if (error) {
    return <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-rose-700">{error}</div>;
  }
  if (!data) {
    return <div className="p-8 text-sm text-slate-500">Loading evaluation metrics...</div>;
  }

  const { kpis, leaderboard, inter_rater_agreement, defect_distribution, language_breakdown } = data;

  return (
    <div className="space-y-6" data-testid="overview-page">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Voice Evaluation Overview</h1>
          <p className="text-sm text-slate-600">
            Multilingual TTS, ASR, and Voice Agent quality benchmarks across English, Quebec French (fr-CA), and Persian (fa).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <a
            href="/api/export/leaderboard?format=csv"
            download="voice-eval-leaderboard.csv"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </a>
          <a
            href="/api/export/leaderboard?format=json"
            download="voice-eval-leaderboard.json"
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700"
          >
            <Download className="h-3.5 w-3.5" />
            Export JSON
          </a>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Top Elo Model</span>
            <Award className="h-4 w-4 text-indigo-600" />
          </div>
          <p className="mt-2 truncate text-lg font-bold text-slate-900" data-testid="kpi-top-model">
            {kpis.top_model || "—"}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {kpis.total_models} models · {kpis.total_comparisons} blind A/B votes
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Mean Composite MOS</span>
            <Gauge className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900" data-testid="kpi-mean-mos">
            {kpis.avg_mos.toFixed(2)} <span className="text-sm font-normal text-slate-400">/ 5.0</span>
          </p>
          <p className="mt-1 text-xs text-slate-500">Mean WER: {(kpis.avg_wer * 100).toFixed(2)}%</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Inter-Rater Cohen&apos;s κ</span>
            <ShieldCheck className="h-4 w-4 text-sky-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900" data-testid="kpi-kappa">
            {inter_rater_agreement.kappa.toFixed(2)}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {inter_rater_agreement.interpretation.replace("_", " ")} ({inter_rater_agreement.paired_items} paired items)
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Avg Latency p95</span>
            <Layers className="h-4 w-4 text-amber-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{kpis.avg_latency_p95_ms.toFixed(0)} ms</p>
          <p className="mt-1 text-xs text-slate-500">
            {kpis.total_runs} runs across {kpis.total_datasets} datasets
          </p>
        </div>
      </div>

      {/* Leaderboard Table */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-100 px-5 py-4">
          <h2 className="text-base font-semibold text-slate-900">Elo &amp; Quality Model Leaderboard</h2>
          <p className="text-xs text-slate-500">
            Ranked by blind A/B Elo rating with aggregated MOS, WER, pronunciation, and p95 TTFA latency.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm" data-testid="leaderboard-table">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Rank</th>
                <th className="px-5 py-3">Model</th>
                <th className="px-5 py-3">Type</th>
                <th className="px-5 py-3 text-right">Elo</th>
                <th className="px-5 py-3 text-right">Win Rate</th>
                <th className="px-5 py-3 text-right">W / L / T</th>
                <th className="px-5 py-3 text-right">Mean MOS</th>
                <th className="px-5 py-3 text-right">Mean WER</th>
                <th className="px-5 py-3 text-right">p95 TTFA</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {leaderboard.map((row, idx) => (
                <tr key={row.model_id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-3 font-semibold text-slate-500">#{idx + 1}</td>
                  <td className="px-5 py-3">
                    <div className="font-semibold text-slate-900">{row.model_name}</div>
                    <div className="text-xs text-slate-500">{row.provider}</div>
                  </td>
                  <td className="px-5 py-3">
                    <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium uppercase text-indigo-700">
                      {row.model_type}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-right font-mono font-bold text-slate-900">{row.elo_rating.toFixed(1)}</td>
                  <td className="px-5 py-3 text-right font-mono text-emerald-700">
                    {(row.win_rate * 100).toFixed(1)}%
                  </td>
                  <td className="px-5 py-3 text-right font-mono text-xs text-slate-600">
                    {row.wins} / {row.losses} / {row.ties}
                  </td>
                  <td className="px-5 py-3 text-right font-mono font-semibold text-slate-900">
                    {row.mean_mos.toFixed(2)}
                  </td>
                  <td className="px-5 py-3 text-right font-mono text-slate-700">
                    {(row.mean_wer * 100).toFixed(2)}%
                  </td>
                  <td className="px-5 py-3 text-right font-mono text-slate-700">{row.latency_p95_ms.toFixed(0)} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">Quality vs. Latency Trade-off (p95 TTFA ms vs. MOS)</h3>
          <p className="mb-4 text-xs text-slate-500">Upper-left is optimal (high MOS, low latency).</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" dataKey="latency_p95_ms" name="p95 Latency" unit="ms" tick={{ fontSize: 11 }} />
                <YAxis type="number" dataKey="mean_mos" name="Mean MOS" domain={[3.0, 5.0]} tick={{ fontSize: 11 }} />
                <ZAxis type="number" dataKey="elo_rating" range={[100, 260]} name="Elo" />
                <Tooltip cursor={{ strokeDasharray: "3 3" }} />
                <Scatter name="Models" data={leaderboard} fill="#4f46e5">
                  {leaderboard.map((entry, idx) => (
                    <Cell key={entry.model_id} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Scatter>
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">Acoustic &amp; Speech Defect Distribution</h3>
          <p className="mb-4 text-xs text-slate-500">Tagged defects across all evaluated multilingual samples.</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={defect_distribution} margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="defect" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[6, 6, 0, 0]} fill="#0ea5e9" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Language Breakdown */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-slate-900">Multilingual Benchmark Breakdown</h3>
        <div className="mt-3 grid grid-cols-1 gap-4 md:grid-cols-3">
          {language_breakdown.map((lang) => (
            <div key={lang.language} className="rounded-lg border border-slate-100 bg-slate-50 p-4">
              <div className="flex items-center justify-between">
                <span className="rounded bg-slate-900 px-2 py-0.5 text-xs font-bold uppercase text-white">
                  {lang.language}
                </span>
                <span className="text-xs text-slate-500">{lang.sample_evaluations} evals</span>
              </div>
              <div className="mt-3 grid grid-cols-3 gap-2 text-center">
                <div>
                  <div className="text-xs text-slate-500">MOS</div>
                  <div className="font-mono text-sm font-bold text-slate-900">{lang.mean_mos.toFixed(2)}</div>
                </div>
                <div>
                  <div className="text-xs text-slate-500">WER</div>
                  <div className="font-mono text-sm font-bold text-slate-900">{(lang.mean_wer * 100).toFixed(1)}%</div>
                </div>
                <div>
                  <div className="text-xs text-slate-500">p50 ms</div>
                  <div className="font-mono text-sm font-bold text-slate-900">{lang.latency_p50_ms.toFixed(0)}</div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
