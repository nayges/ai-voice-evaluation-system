import { useEffect, useState } from "react";
import { Calculator, Database } from "lucide-react";
import { api, EvalDataset, TextEvalResult } from "../api/client";

export default function DatasetsPage() {
  const [datasets, setDatasets] = useState<EvalDataset[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<EvalDataset | null>(null);
  const [langFilter, setLangFilter] = useState("all");

  // Instant WER/CER evaluator state
  const [refText, setRefText] = useState("Your dental appointment has been rescheduled to Tuesday at ten thirty.");
  const [hypText, setHypText] = useState("Your dental appointment has been rescheduled to Tuesday at ten twenty.");
  const [evalLang, setEvalLang] = useState("en");
  const [evalSnr, setEvalSnr] = useState(24);
  const [evalTtfa, setEvalTtfa] = useState(240);
  const [evalResult, setEvalResult] = useState<TextEvalResult | null>(null);

  useEffect(() => {
    api.listDatasets().then((list) => {
      setDatasets(list);
      if (list.length > 0) setSelectedId(list[0].id);
    });
  }, []);

  useEffect(() => {
    if (selectedId !== null) {
      api.getDataset(selectedId, langFilter).then(setDetail);
    }
  }, [selectedId, langFilter]);

  const handleInstantEval = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api.evaluateText({
      reference_transcript: refText,
      hypothesis_transcript: hypText,
      language: evalLang,
      snr_db: evalSnr,
      ttfa_ms: evalTtfa,
    });
    setEvalResult(res);
  };

  return (
    <div className="space-y-6" data-testid="datasets-page">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Datasets &amp; Sample Inspector</h1>
        <p className="text-sm text-slate-600">
          Inspect multilingual audio fixtures, acoustic conditions, and run instant WER/CER + defect diagnostics.
        </p>
      </div>

      {/* Dataset selector cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {datasets.map((ds) => (
          <button
            key={ds.id}
            type="button"
            onClick={() => {
              setSelectedId(ds.id);
              setLangFilter("all");
            }}
            className={`rounded-xl border p-4 text-left transition ${
              selectedId === ds.id
                ? "border-indigo-600 bg-indigo-50/40 shadow-sm"
                : "border-slate-200 bg-white hover:border-slate-300"
            }`}
          >
            <div className="flex items-center justify-between">
              <Database className="h-4 w-4 text-indigo-600" />
              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold uppercase text-slate-700">
                {ds.language}
              </span>
            </div>
            <h2 className="mt-2 font-semibold text-slate-900">{ds.name}</h2>
            <p className="mt-1 line-clamp-2 text-xs text-slate-500">{ds.description}</p>
            <p className="mt-2 text-xs font-medium text-indigo-700">{ds.sample_count} audio samples</p>
          </button>
        ))}
      </div>

      {/* Samples table */}
      {detail && (
        <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
            <div>
              <h3 className="text-base font-semibold text-slate-900">{detail.name}</h3>
              <p className="text-xs text-slate-500">Domain: {detail.domain}</p>
            </div>
            <div className="flex items-center gap-1.5">
              {["all", "en", "fr-CA", "fa"].map((lang) => (
                <button
                  key={lang}
                  type="button"
                  data-testid={`lang-filter-${lang}`}
                  onClick={() => setLangFilter(lang)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                    langFilter === lang
                      ? "bg-slate-900 text-white"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  {lang === "all" ? "All" : lang}
                </button>
              ))}
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs" data-testid="samples-table">
              <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Lang</th>
                  <th className="px-4 py-3">Condition</th>
                  <th className="px-4 py-3">Reference Transcript</th>
                  <th className="px-4 py-3 text-right">SNR (dB)</th>
                  <th className="px-4 py-3 text-right">WPM</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(detail.samples || []).map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono font-bold text-indigo-700">{s.sample_code}</td>
                    <td className="px-4 py-3 uppercase text-slate-600">{s.language}</td>
                    <td className="px-4 py-3">
                      <span className="rounded bg-amber-50 px-2 py-0.5 font-medium text-amber-800">
                        {s.acoustic_condition}
                      </span>
                    </td>
                    <td className="max-w-md px-4 py-3 text-slate-800" dir={s.language === "fa" ? "rtl" : "ltr"}>
                      {s.reference_transcript}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-slate-700">{s.snr_db.toFixed(1)}</td>
                    <td className="px-4 py-3 text-right font-mono text-slate-700">{s.speaking_rate_wpm.toFixed(0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Instant WER/CER Evaluator */}
      <form onSubmit={handleInstantEval} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center gap-2">
          <Calculator className="h-4 w-4 text-indigo-600" />
          <h3 className="text-base font-semibold text-slate-900">Instant Multilingual WER / CER &amp; Defect Analyzer</h3>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold text-slate-600">Reference Transcript</label>
            <textarea
              rows={2}
              value={refText}
              onChange={(e) => setRefText(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600">Hypothesis Transcript</label>
            <textarea
              rows={2}
              value={hypText}
              onChange={(e) => setHypText(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2.5 text-sm"
            />
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600">Language</label>
            <select
              value={evalLang}
              onChange={(e) => setEvalLang(e.target.value)}
              className="mt-1 rounded-lg border border-slate-300 px-3 py-2 text-xs"
            >
              <option value="en">English (en)</option>
              <option value="fr-CA">Quebec French (fr-CA)</option>
              <option value="fa">Persian (fa)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600">SNR (dB)</label>
            <input
              type="number"
              value={evalSnr}
              onChange={(e) => setEvalSnr(Number(e.target.value))}
              className="mt-1 w-24 rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600">TTFA (ms)</label>
            <input
              type="number"
              value={evalTtfa}
              onChange={(e) => setEvalTtfa(Number(e.target.value))}
              className="mt-1 w-28 rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <button
            type="submit"
            data-testid="instant-eval-btn"
            className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            Compute Metrics
          </button>
        </div>

        {evalResult && (
          <div
            className="mt-4 grid grid-cols-2 gap-3 rounded-lg border border-indigo-100 bg-indigo-50/50 p-4 sm:grid-cols-5"
            data-testid="instant-eval-result"
          >
            <div>
              <div className="text-xs text-slate-500">WER</div>
              <div className="font-mono text-base font-bold text-slate-900">{(evalResult.wer * 100).toFixed(2)}%</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">CER</div>
              <div className="font-mono text-base font-bold text-slate-900">{(evalResult.cer * 100).toFixed(2)}%</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Composite MOS</div>
              <div className="font-mono text-base font-bold text-emerald-700">{evalResult.mos_score.toFixed(2)}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Pronunciation</div>
              <div className="font-mono text-base font-bold text-slate-900">{evalResult.pronunciation_score.toFixed(1)}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Defect Tags</div>
              <div className="text-xs font-semibold text-rose-700">
                {evalResult.defect_tags.length ? evalResult.defect_tags.join(", ") : "None"}
              </div>
            </div>
          </div>
        )}
      </form>
    </div>
  );
}
