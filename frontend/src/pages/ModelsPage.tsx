import { useEffect, useState } from "react";
import { Cpu, Plus } from "lucide-react";
import { api, VoiceModel } from "../api/client";

export default function ModelsPage() {
  const [models, setModels] = useState<VoiceModel[]>([]);
  const [name, setName] = useState("");
  const [provider, setProvider] = useState("");
  const [modelType, setModelType] = useState<"tts" | "asr" | "voice_agent">("tts");
  const [languages, setLanguages] = useState("en, fr-CA, fa");
  const [cost, setCost] = useState(0.014);
  const [targetLatency, setTargetLatency] = useState(220);
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);

  const loadModels = () => api.listModels().then(setModels);

  useEffect(() => {
    loadModels();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.createModel({
        name: name.trim(),
        provider: provider.trim(),
        model_type: modelType,
        version: "1.0",
        languages: languages
          .split(",")
          .map((l) => l.trim())
          .filter(Boolean),
        cost_per_1k_chars_usd: cost,
        target_latency_ms: targetLatency,
        description: description.trim() || "Registered voice evaluation model.",
      });
      setName("");
      setProvider("");
      setDescription("");
      await loadModels();
    } catch (err) {
      setError(String(err));
    }
  };

  return (
    <div className="space-y-6" data-testid="models-page">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Voice Models Registry</h1>
        <p className="text-sm text-slate-600">
          Manage evaluated TTS, ASR, and speech-to-speech voice agent models with latency targets and cost metadata.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {models.map((m) => (
          <div key={m.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm" data-testid="model-card">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
                  <Cpu className="h-4 w-4" />
                </div>
                <div>
                  <h2 className="font-bold text-slate-900">{m.name}</h2>
                  <p className="text-xs text-slate-500">
                    {m.provider} · v{m.version}
                  </p>
                </div>
              </div>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold uppercase text-slate-700">
                {m.model_type}
              </span>
            </div>
            <p className="mt-3 text-xs text-slate-600">{m.description}</p>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs">
              <div className="flex gap-1">
                {m.languages.map((lang) => (
                  <span key={lang} className="rounded bg-indigo-50 px-2 py-0.5 font-semibold text-indigo-700">
                    {lang}
                  </span>
                ))}
              </div>
              <div className="font-mono text-slate-600">
                ${m.cost_per_1k_chars_usd.toFixed(3)}/1k · {m.target_latency_ms}ms target
              </div>
            </div>
          </div>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">Register Voice Model</h2>
        {error && <p className="mt-2 text-xs text-rose-600">{error}</p>}
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
          <input
            type="text"
            placeholder="Model name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            data-testid="model-name-input"
            required
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="text"
            placeholder="Provider"
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            data-testid="model-provider-input"
            required
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={modelType}
            onChange={(e) => setModelType(e.target.value as "tts" | "asr" | "voice_agent")}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="tts">TTS</option>
            <option value="asr">ASR</option>
            <option value="voice_agent">Voice Agent</option>
          </select>
          <input
            type="text"
            placeholder="Languages (comma-separated)"
            value={languages}
            onChange={(e) => setLanguages(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="number"
            step="0.001"
            value={cost}
            onChange={(e) => setCost(Number(e.target.value))}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="number"
            value={targetLatency}
            onChange={(e) => setTargetLatency(Number(e.target.value))}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <input
            type="text"
            placeholder="Short model description..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            data-testid="register-model-btn"
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            Register Model
          </button>
        </div>
      </form>
    </div>
  );
}
