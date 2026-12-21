import { useEffect, useState } from "react";
import { Download, GitCompare, Play } from "lucide-react";
import { api, EvalDataset, EvalRun, RegressionDiff, VoiceModel } from "../api/client";

export default function RunsPage() {
  const [runs, setRuns] = useState<EvalRun[]>([]);
  const [models, setModels] = useState<VoiceModel[]>([]);
  const [datasets, setDatasets] = useState<EvalDataset[]>([]);

  // Regression diff state
  const [baselineId, setBaselineId] = useState<number>(0);
  const [candidateId, setCandidateId] = useState<number>(0);
  const [diff, setDiff] = useState<RegressionDiff | null>(null);

  // New run form
  const [runName, setRunName] = useState("");
  const [runModelId, setRunModelId] = useState<number>(0);
  const [runDatasetId, setRunDatasetId] = useState<number>(0);
  const [creating, setCreating] = useState(false);

  const loadAll = async () => {
    const [rList, mList, dList] = await Promise.all([api.listRuns(), api.listModels(), api.listDatasets()]);
    setRuns(rList);
    setModels(mList);
    setDatasets(dList);
    if (mList.length > 0 && runModelId === 0) setRunModelId(mList[0].id);
    if (dList.length > 0 && runDatasetId === 0) setRunDatasetId(dList[0].id);

    // Pick two runs on the same dataset for initial regression diff
    if (rList.length >= 2 && baselineId === 0) {
      const sameDs = rList.filter((r) => r.dataset_id === rList[0].dataset_id);
      const b = sameDs.length >= 2 ? sameDs[sameDs.length - 1].id : rList[1].id;
      const c = sameDs.length >= 2 ? sameDs[0].id : rList[0].id;
      setBaselineId(b);
      setCandidateId(c);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  useEffect(() => {
    if (baselineId > 0 && candidateId > 0) {
      api.compareRuns(baselineId, candidateId).then(setDiff).catch(() => setDiff(null));
    }
  }, [baselineId, candidateId]);

  const handleCreateRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!runName.trim() || !runModelId || !runDatasetId) return;
    setCreating(true);
    try {
      await api.createRun({
        name: runName.trim(),
        model_id: runModelId,
        dataset_id: runDatasetId,
        notes: "Triggered from evaluation dashboard.",
      });
      setRunName("");
      await loadAll();
    } finally {
      setCreating(false);
    }
  };

  const verdictBadge = (verdict: string) => {
    if (verdict === "improved") return "bg-emerald-100 text-emerald-800 border-emerald-200";
    if (verdict === "regressed") return "bg-rose-100 text-rose-800 border-rose-200";
    return "bg-slate-100 text-slate-700 border-slate-200";
  };

  return (
    <div className="space-y-6" data-testid="runs-page">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Evaluation Runs &amp; Regression Diff</h1>
        <p className="text-sm text-slate-600">
          Run deterministic multilingual evaluations, export benchmark reports, and compare candidate models against baselines.
        </p>
      </div>

      {/* Launch New Run */}
      <form onSubmit={handleCreateRun} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900">Launch New Evaluation Run</h2>
        <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-4">
          <input
            type="text"
            placeholder="Run name (e.g., NovaVoice v2.5 RC1)"
            value={runName}
            onChange={(e) => setRunName(e.target.value)}
            data-testid="new-run-name"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            required
          />
          <select
            value={runModelId}
            onChange={(e) => setRunModelId(Number(e.target.value))}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            {models.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>
          <select
            value={runDatasetId}
            onChange={(e) => setRunDatasetId(Number(e.target.value))}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={creating}
            data-testid="launch-run-btn"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            {creating ? "Running..." : "Run Evaluation"}
          </button>
        </div>
      </form>

      {/* Regression Diff Comparator */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm" data-testid="regression-diff-panel">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <GitCompare className="h-4 w-4 text-indigo-600" />
            <h2 className="text-base font-semibold text-slate-900">Run Comparison &amp; Regression Diff</h2>
          </div>
          {diff && (
            <span
              data-testid="regression-verdict"
              className={`rounded-full border px-3 py-1 text-xs font-bold uppercase ${verdictBadge(diff.verdict)}`}
            >
              Verdict: {diff.verdict}
            </span>
          )}
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold text-slate-600">Baseline Run</label>
            <select
              value={baselineId}
              onChange={(e) => setBaselineId(Number(e.target.value))}
              data-testid="baseline-select"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  #{r.id} {r.name} ({r.model_name})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600">Candidate Run</label>
            <select
              value={candidateId}
              onChange={(e) => setCandidateId(Number(e.target.value))}
              data-testid="candidate-select"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  #{r.id} {r.name} ({r.model_name})
                </option>
              ))}
            </select>
          </div>
        </div>

        {diff && (
          <div className="mt-4 space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">MOS Delta</div>
                <div className="font-mono text-base font-bold text-slate-900">
                  {diff.deltas.mean_mos >= 0 ? "+" : ""}
                  {diff.deltas.mean_mos.toFixed(2)}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">WER Delta</div>
                <div className="font-mono text-base font-bold text-slate-900">
                  {diff.deltas.mean_wer >= 0 ? "+" : ""}
                  {(diff.deltas.mean_wer * 100).toFixed(2)}%
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">p95 Latency Delta</div>
                <div className="font-mono text-base font-bold text-slate-900">
                  {diff.deltas.latency_p95_ms >= 0 ? "+" : ""}
                  {diff.deltas.latency_p95_ms.toFixed(1)} ms
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">Defect Rate Delta</div>
                <div className="font-mono text-base font-bold text-slate-900">
                  {diff.deltas.defect_rate >= 0 ? "+" : ""}
                  {(diff.deltas.defect_rate * 100).toFixed(1)}%
                </div>
              </div>
            </div>

            {diff.per_sample.length > 0 && (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Sample</th>
                      <th className="px-3 py-2">Lang</th>
                      <th className="px-3 py-2 text-right">Base WER</th>
                      <th className="px-3 py-2 text-right">Cand WER</th>
                      <th className="px-3 py-2 text-right">Base MOS</th>
                      <th className="px-3 py-2 text-right">Cand MOS</th>
                      <th className="px-3 py-2 text-right">TTFA Delta</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {diff.per_sample.slice(0, 8).map((row) => (
                      <tr key={row.sample_id}>
                        <td className="px-3 py-2 font-mono font-semibold text-indigo-700">{row.sample_code}</td>
                        <td className="px-3 py-2 uppercase text-slate-600">{row.language}</td>
                        <td className="px-3 py-2 text-right font-mono">{(row.baseline_wer * 100).toFixed(1)}%</td>
                        <td className="px-3 py-2 text-right font-mono">{(row.candidate_wer * 100).toFixed(1)}%</td>
                        <td className="px-3 py-2 text-right font-mono">{row.baseline_mos.toFixed(2)}</td>
                        <td className="px-3 py-2 text-right font-mono">{row.candidate_mos.toFixed(2)}</td>
                        <td className="px-3 py-2 text-right font-mono">
                          {row.ttfa_delta_ms >= 0 ? "+" : ""}
                          {row.ttfa_delta_ms.toFixed(0)} ms
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Runs Table */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-100 px-5 py-4">
          <h2 className="text-base font-semibold text-slate-900">All Evaluation Runs</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs" data-testid="runs-table">
            <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Run</th>
                <th className="px-4 py-3">Model</th>
                <th className="px-4 py-3">Dataset</th>
                <th className="px-4 py-3 text-right">MOS</th>
                <th className="px-4 py-3 text-right">WER</th>
                <th className="px-4 py-3 text-right">p50 / p95 ms</th>
                <th className="px-4 py-3 text-right">Export</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {runs.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-semibold text-slate-900">{r.name}</td>
                  <td className="px-4 py-3 text-slate-700">{r.model_name}</td>
                  <td className="px-4 py-3 text-slate-600">{r.dataset_name}</td>
                  <td className="px-4 py-3 text-right font-mono font-bold text-emerald-700">{r.mean_mos.toFixed(2)}</td>
                  <td className="px-4 py-3 text-right font-mono">{(r.mean_wer * 100).toFixed(2)}%</td>
                  <td className="px-4 py-3 text-right font-mono">
                    {r.latency_p50_ms.toFixed(0)} / {r.latency_p95_ms.toFixed(0)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex gap-1.5">
                      <a
                        href={`/api/export/runs/${r.id}?format=csv`}
                        download={`voice-eval-run-${r.id}.csv`}
                        className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="h-3 w-3" /> CSV
                      </a>
                      <a
                        href={`/api/export/runs/${r.id}?format=json`}
                        download={`voice-eval-run-${r.id}.json`}
                        className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-slate-700 hover:bg-slate-100"
                      >
                        JSON
                      </a>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
