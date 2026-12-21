export interface VoiceModel {
  id: number;
  name: string;
  provider: string;
  model_type: "tts" | "asr" | "voice_agent";
  version: string;
  languages: string[];
  cost_per_1k_chars_usd: number;
  target_latency_ms: number;
  description: string;
  created_at: string;
}

export interface LeaderboardEntry {
  model_id: number;
  model_name: string;
  provider: string;
  model_type: string;
  wins: number;
  losses: number;
  ties: number;
  matches: number;
  elo_rating: number;
  win_rate: number;
  mean_mos: number;
  mean_wer: number;
  mean_pronunciation: number;
  mean_prosody: number;
  latency_p95_ms: number;
}

export interface OverviewData {
  kpis: {
    total_models: number;
    total_datasets: number;
    total_runs: number;
    total_comparisons: number;
    avg_mos: number;
    avg_wer: number;
    avg_latency_p95_ms: number;
    cohens_kappa: number;
    kappa_interpretation: string;
    top_model: string | null;
  };
  leaderboard: LeaderboardEntry[];
  inter_rater_agreement: {
    kappa: number;
    observed_agreement: number;
    expected_agreement: number;
    paired_items: number;
    interpretation: string;
  };
  defect_distribution: { defect: string; count: number }[];
  language_breakdown: {
    language: string;
    sample_evaluations: number;
    mean_wer: number;
    mean_cer: number;
    mean_mos: number;
    latency_p50_ms: number;
  }[];
}

export interface AudioSample {
  id: number;
  dataset_id: number;
  sample_code: string;
  language: string;
  prompt_text: string;
  reference_transcript: string;
  acoustic_condition: string;
  duration_sec: number;
  sample_rate_hz: number;
  peak_dbfs: number;
  snr_db: number;
  clipping_ratio: number;
  pause_ratio: number;
  speaking_rate_wpm: number;
  created_at: string;
}

export interface EvalDataset {
  id: number;
  name: string;
  description: string;
  language: string;
  domain: string;
  sample_count: number;
  created_at: string;
  samples?: AudioSample[];
}

export interface EvalRun {
  id: number;
  name: string;
  model_id: number;
  model_name: string;
  dataset_id: number;
  dataset_name: string;
  status: string;
  notes: string;
  mean_wer: number;
  mean_cer: number;
  mean_mos: number;
  mean_prosody: number;
  mean_pronunciation: number;
  latency_p50_ms: number;
  latency_p95_ms: number;
  defect_rate: number;
  sample_count: number;
  created_at: string;
}

export interface RegressionDiff {
  baseline_run_id: number;
  baseline_run_name: string;
  candidate_run_id: number;
  candidate_run_name: string;
  verdict: "improved" | "regressed" | "neutral";
  deltas: {
    mean_wer: number;
    mean_cer: number;
    mean_mos: number;
    mean_prosody: number;
    mean_pronunciation: number;
    latency_p50_ms: number;
    latency_p95_ms: number;
    defect_rate: number;
  };
  per_sample: {
    sample_id: number;
    sample_code: string;
    language: string;
    baseline_wer: number;
    candidate_wer: number;
    wer_delta: number;
    baseline_mos: number;
    candidate_mos: number;
    mos_delta: number;
    baseline_ttfa_ms: number;
    candidate_ttfa_ms: number;
    ttfa_delta_ms: number;
  }[];
}

export interface BlindPair {
  sample: AudioSample;
  model_a: {
    id: number;
    name: string;
    provider: string;
    hypothesis_transcript: string;
    wer: number;
    mos_score: number;
    ttfa_ms: number;
    defect_tags: string[];
  };
  model_b: {
    id: number;
    name: string;
    provider: string;
    hypothesis_transcript: string;
    wer: number;
    mos_score: number;
    ttfa_ms: number;
    defect_tags: string[];
  };
  valid_defect_tags: string[];
}

export interface ABComparison {
  id: number;
  sample_id: number;
  sample_code: string;
  language: string;
  model_a_id: number;
  model_a_name: string;
  model_b_id: number;
  model_b_name: string;
  rater_id: string;
  rater_type: "human" | "automated";
  winner: "A" | "B" | "tie";
  naturalness_pref: "A" | "B" | "tie";
  intelligibility_pref: "A" | "B" | "tie";
  defect_tags_a: string[];
  defect_tags_b: string[];
  rationale: string;
  created_at: string;
}

export interface TextEvalResult {
  wer: number;
  cer: number;
  mos_score: number;
  prosody_score: number;
  pronunciation_score: number;
  defect_tags: string[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`API ${res.status}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getOverview: () => request<OverviewData>("/api/overview"),
  listModels: () => request<VoiceModel[]>("/api/models"),
  createModel: (payload: Omit<VoiceModel, "id" | "created_at">) =>
    request<VoiceModel>("/api/models", { method: "POST", body: JSON.stringify(payload) }),
  listDatasets: (language?: string) =>
    request<EvalDataset[]>(`/api/datasets${language && language !== "all" ? `?language=${encodeURIComponent(language)}` : ""}`),
  getDataset: (id: number, language?: string) =>
    request<EvalDataset>(`/api/datasets/${id}${language && language !== "all" ? `?language=${encodeURIComponent(language)}` : ""}`),
  listRuns: () => request<EvalRun[]>("/api/runs"),
  createRun: (payload: { name: string; model_id: number; dataset_id: number; notes: string }) =>
    request<EvalRun>("/api/runs", { method: "POST", body: JSON.stringify(payload) }),
  compareRuns: (baselineId: number, candidateId: number) =>
    request<RegressionDiff>(`/api/runs/compare?baseline_id=${baselineId}&candidate_id=${candidateId}`),
  getNextPair: (offset: number, language?: string) =>
    request<BlindPair>(`/api/ab/next-pair?offset=${offset}${language && language !== "all" ? `&language=${encodeURIComponent(language)}` : ""}`),
  listComparisons: (limit = 30) => request<ABComparison[]>(`/api/ab/comparisons?limit=${limit}`),
  submitComparison: (payload: {
    sample_id: number;
    model_a_id: number;
    model_b_id: number;
    rater_id: string;
    rater_type: "human" | "automated";
    winner: "A" | "B" | "tie";
    naturalness_pref: "A" | "B" | "tie";
    intelligibility_pref: "A" | "B" | "tie";
    defect_tags_a: string[];
    defect_tags_b: string[];
    rationale: string;
  }) => request<ABComparison>("/api/ab/comparisons", { method: "POST", body: JSON.stringify(payload) }),
  evaluateText: (payload: {
    reference_transcript: string;
    hypothesis_transcript: string;
    language: string;
    snr_db: number;
    ttfa_ms: number;
  }) => request<TextEvalResult>("/api/evaluate/text", { method: "POST", body: JSON.stringify(payload) }),
};
