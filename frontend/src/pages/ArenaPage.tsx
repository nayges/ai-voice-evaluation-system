import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Eye, EyeOff, RefreshCw, Scale } from "lucide-react";
import { ABComparison, api, BlindPair } from "../api/client";

const WAVEFORM_BARS_A = [28, 52, 74, 46, 88, 62, 40, 78, 92, 54, 36, 68, 84, 58, 42, 72, 60, 34, 48, 66];
const WAVEFORM_BARS_B = [36, 48, 64, 80, 52, 70, 86, 44, 60, 76, 50, 42, 68, 74, 56, 38, 62, 82, 46, 58];

export default function ArenaPage() {
  const [offset, setOffset] = useState(0);
  const [language, setLanguage] = useState("all");
  const [pair, setPair] = useState<BlindPair | null>(null);
  const [comparisons, setComparisons] = useState<ABComparison[]>([]);
  const [revealed, setRevealed] = useState(false);

  const [raterId, setRaterId] = useState("rater_nina");
  const [winner, setWinner] = useState<"A" | "B" | "tie">("A");
  const [naturalness, setNaturalness] = useState<"A" | "B" | "tie">("A");
  const [intelligibility, setIntelligibility] = useState<"A" | "B" | "tie">("tie");
  const [tagsA, setTagsA] = useState<string[]>([]);
  const [tagsB, setTagsB] = useState<string[]>([]);
  const [rationale, setRationale] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadPair = useCallback(async (nextOffset: number, lang: string) => {
    const [p, cmps] = await Promise.all([api.getNextPair(nextOffset, lang), api.listComparisons(15)]);
    setPair(p);
    setComparisons(cmps);
    setRevealed(false);
    setTagsA([]);
    setTagsB([]);
    setRationale("");
  }, []);

  useEffect(() => {
    loadPair(offset, language);
  }, [offset, language, loadPair]);

  const toggleTag = (side: "A" | "B", tag: string) => {
    const setter = side === "A" ? setTagsA : setTagsB;
    setter((prev) => (prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pair) return;
    await api.submitComparison({
      sample_id: pair.sample.id,
      model_a_id: pair.model_a.id,
      model_b_id: pair.model_b.id,
      rater_id: raterId.trim() || "rater_nina",
      rater_type: "human",
      winner,
      naturalness_pref: naturalness,
      intelligibility_pref: intelligibility,
      defect_tags_a: tagsA,
      defect_tags_b: tagsB,
      rationale: rationale.trim() || "Side-by-side blind evaluation.",
    });
    setRevealed(true);
    setStatusMsg(`Saved judgment (${winner}) — Model A was ${pair.model_a.name}, Model B was ${pair.model_b.name}.`);
    const updated = await api.listComparisons(15);
    setComparisons(updated);
  };

  return (
    <div className="space-y-6" data-testid="arena-page">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Blind A/B Evaluation Arena</h1>
          <p className="text-sm text-slate-600">
            Side-by-side preference scoring and acoustic defect tagging. Model identities stay hidden until submitted.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label="Filter language"
            value={language}
            onChange={(e) => {
              setLanguage(e.target.value);
              setOffset(0);
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700"
          >
            <option value="all">All Languages</option>
            <option value="en">English (en)</option>
            <option value="fr-CA">Quebec French (fr-CA)</option>
            <option value="fa">Persian (fa)</option>
          </select>
          <button
            type="button"
            onClick={() => setRevealed((r) => !r)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            {revealed ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
            {revealed ? "Hide Models" : "Reveal Models"}
          </button>
          <button
            type="button"
            onClick={() => {
              setStatusMsg(null);
              setOffset((o) => o + 1);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Next Pair
          </button>
        </div>
      </div>

      {statusMsg && (
        <div
          className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800"
          data-testid="arena-status-banner"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {statusMsg}
        </div>
      )}

      {pair && (
        <form onSubmit={handleSubmit} className="space-y-5">
          {/* Sample Context Card */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="rounded bg-indigo-600 px-2 py-0.5 text-xs font-bold text-white">
                  {pair.sample.sample_code}
                </span>
                <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold uppercase text-slate-700">
                  {pair.sample.language}
                </span>
                <span className="rounded bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800">
                  {pair.sample.acoustic_condition}
                </span>
              </div>
              <div className="flex gap-4 font-mono text-xs text-slate-500">
                <span>SNR: {pair.sample.snr_db} dB</span>
                <span>Peak: {pair.sample.peak_dbfs} dBFS</span>
                <span>Rate: {pair.sample.speaking_rate_wpm} wpm</span>
              </div>
            </div>
            <p className="mt-3 text-xs font-semibold uppercase tracking-wider text-slate-400">Reference Transcript</p>
            <p className="mt-1 text-base font-medium text-slate-900" dir={pair.sample.language === "fa" ? "rtl" : "ltr"}>
              {pair.sample.reference_transcript}
            </p>
          </div>

          {/* Side-by-side Blind Cards */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            {(["A", "B"] as const).map((side) => {
              const m = side === "A" ? pair.model_a : pair.model_b;
              const bars = side === "A" ? WAVEFORM_BARS_A : WAVEFORM_BARS_B;
              const activeTags = side === "A" ? tagsA : tagsB;
              return (
                <div key={side} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex items-center justify-between">
                    <h2 className="text-base font-bold text-slate-900">
                      {revealed ? `Model ${side}: ${m.name}` : `Blind Model ${side}`}
                    </h2>
                    <span className="font-mono text-xs text-slate-500">TTFA {m.ttfa_ms.toFixed(0)} ms</span>
                  </div>

                  {/* Synthetic Waveform Envelope */}
                  <div className="mt-3 flex h-12 items-end gap-1 rounded-lg bg-slate-50 px-3 py-2">
                    {bars.map((h, i) => (
                      <div
                        key={i}
                        style={{ height: `${h}%` }}
                        className={`flex-1 rounded-sm ${side === "A" ? "bg-indigo-400" : "bg-sky-400"}`}
                      />
                    ))}
                  </div>

                  <p className="mt-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Model {side} Output Transcript
                  </p>
                  <p
                    className="mt-1 rounded-lg bg-slate-50 p-3 text-sm text-slate-800"
                    dir={pair.sample.language === "fa" ? "rtl" : "ltr"}
                  >
                    {m.hypothesis_transcript}
                  </p>

                  <div className="mt-3 flex gap-4 font-mono text-xs text-slate-600">
                    <span>WER: {(m.wer * 100).toFixed(2)}%</span>
                    <span>Composite MOS: {m.mos_score.toFixed(2)}</span>
                  </div>

                  <div className="mt-4">
                    <p className="text-xs font-semibold text-slate-600">Tag Observed Defects (Model {side})</p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {pair.valid_defect_tags.map((tag) => {
                        const selected = activeTags.includes(tag);
                        return (
                          <button
                            key={tag}
                            type="button"
                            onClick={() => toggleTag(side, tag)}
                            className={`rounded-full border px-2.5 py-1 text-xs font-medium transition ${
                              selected
                                ? "border-rose-500 bg-rose-50 text-rose-700"
                                : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                            }`}
                          >
                            {tag}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Scoring Controls */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
              <div>
                <label className="block text-xs font-semibold text-slate-600">Overall Winner</label>
                <div className="mt-1.5 flex gap-1.5">
                  {(["A", "tie", "B"] as const).map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      data-testid={`winner-btn-${opt}`}
                      onClick={() => setWinner(opt)}
                      className={`flex-1 rounded-lg border py-2 text-xs font-bold ${
                        winner === opt
                          ? "border-indigo-600 bg-indigo-600 text-white"
                          : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      {opt === "tie" ? "Tie" : `Model ${opt}`}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600">Naturalness Pref</label>
                <select
                  value={naturalness}
                  onChange={(e) => setNaturalness(e.target.value as "A" | "B" | "tie")}
                  className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                >
                  <option value="A">Model A</option>
                  <option value="tie">Tie</option>
                  <option value="B">Model B</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600">Intelligibility Pref</label>
                <select
                  value={intelligibility}
                  onChange={(e) => setIntelligibility(e.target.value as "A" | "B" | "tie")}
                  className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                >
                  <option value="A">Model A</option>
                  <option value="tie">Tie</option>
                  <option value="B">Model B</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600">Rater ID</label>
                <input
                  type="text"
                  value={raterId}
                  onChange={(e) => setRaterId(e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-end gap-3">
              <div className="flex-1">
                <label className="block text-xs font-semibold text-slate-600">Evaluation Rationale</label>
                <input
                  type="text"
                  placeholder="Describe prosody, pronunciation, pacing, or noise artifacts..."
                  value={rationale}
                  onChange={(e) => setRationale(e.target.value)}
                  data-testid="arena-rationale-input"
                  className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <button
                type="submit"
                data-testid="arena-submit-btn"
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
              >
                <Scale className="h-4 w-4" />
                Submit Blind Judgment
              </button>
            </div>
          </div>
        </form>
      )}

      {/* Recent Comparisons */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-100 px-5 py-3.5">
          <h3 className="text-sm font-semibold text-slate-900">Recent A/B Judgments</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs" data-testid="comparisons-table">
            <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Sample</th>
                <th className="px-4 py-2.5">Model A vs Model B</th>
                <th className="px-4 py-2.5">Winner</th>
                <th className="px-4 py-2.5">Rater</th>
                <th className="px-4 py-2.5">Rationale</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {comparisons.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-2.5 font-mono font-semibold text-slate-700">
                    {c.sample_code} ({c.language})
                  </td>
                  <td className="px-4 py-2.5 text-slate-700">
                    {c.model_a_name} <span className="text-slate-400">vs</span> {c.model_b_name}
                  </td>
                  <td className="px-4 py-2.5">
                    <span className="rounded-full bg-indigo-50 px-2 py-0.5 font-bold text-indigo-700">{c.winner}</span>
                  </td>
                  <td className="px-4 py-2.5 text-slate-500">{c.rater_id}</td>
                  <td className="px-4 py-2.5 text-slate-600">{c.rationale}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
