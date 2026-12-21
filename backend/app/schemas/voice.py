from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class VoiceModelCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    provider: str = Field(..., min_length=2, max_length=80)
    model_type: Literal["tts", "asr", "voice_agent"]
    version: str = Field(default="1.0", max_length=40)
    languages: list[str] = Field(default_factory=lambda: ["en"])
    cost_per_1k_chars_usd: float = Field(default=0.015, ge=0.0)
    target_latency_ms: int = Field(default=250, ge=10)
    description: str = Field(default="")


class VoiceModelRead(VoiceModelCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class AudioSampleCreate(BaseModel):
    sample_code: str = Field(..., min_length=2, max_length=64)
    language: str = Field(..., min_length=2, max_length=16)
    prompt_text: str = Field(..., min_length=2)
    reference_transcript: str = Field(..., min_length=2)
    acoustic_condition: str = Field(default="clean", max_length=40)
    duration_sec: float = Field(default=4.5, gt=0.1)
    sample_rate_hz: int = Field(default=24000, ge=8000)
    peak_dbfs: float = Field(default=-3.2, le=0.0)
    snr_db: float = Field(default=28.0)
    clipping_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    pause_ratio: float = Field(default=0.12, ge=0.0, le=1.0)
    speaking_rate_wpm: float = Field(default=148.0, gt=20.0)


class AudioSampleRead(AudioSampleCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    dataset_id: int
    created_at: datetime


class EvalDatasetCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=140)
    description: str = Field(default="")
    language: str = Field(default="multilingual", max_length=32)
    domain: str = Field(default="general", max_length=64)


class EvalDatasetRead(EvalDatasetCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sample_count: int = 0
    created_at: datetime


class EvalDatasetDetail(EvalDatasetRead):
    samples: list[AudioSampleRead] = []


class SampleHypothesisInput(BaseModel):
    sample_id: int
    hypothesis_transcript: str
    ttfa_ms: float = Field(default=240.0, ge=10.0)
    rtf: float = Field(default=0.18, gt=0.0)


class EvalRunCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    model_id: int
    dataset_id: int
    notes: str = Field(default="")
    samples: list[SampleHypothesisInput] = Field(default_factory=list)


class MetricResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    run_id: int
    sample_id: int
    sample_code: str = ""
    language: str = ""
    reference_transcript: str = ""
    hypothesis_transcript: str
    wer: float
    cer: float
    mos_score: float
    prosody_score: float
    pronunciation_score: float
    ttfa_ms: float
    rtf: float
    defect_tags: list[str]
    created_at: datetime


class EvalRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    model_id: int
    model_name: str = ""
    dataset_id: int
    dataset_name: str = ""
    status: str
    notes: str
    mean_wer: float
    mean_cer: float
    mean_mos: float
    mean_prosody: float
    mean_pronunciation: float
    latency_p50_ms: float
    latency_p95_ms: float
    defect_rate: float
    sample_count: int
    created_at: datetime


class EvalRunDetail(EvalRunRead):
    metric_results: list[MetricResultRead] = []


class ABComparisonCreate(BaseModel):
    sample_id: int
    model_a_id: int
    model_b_id: int
    rater_id: str = Field(..., min_length=2, max_length=80)
    rater_type: Literal["human", "automated"] = "human"
    winner: Literal["A", "B", "tie"]
    naturalness_pref: Literal["A", "B", "tie"] = "tie"
    intelligibility_pref: Literal["A", "B", "tie"] = "tie"
    defect_tags_a: list[str] = Field(default_factory=list)
    defect_tags_b: list[str] = Field(default_factory=list)
    rationale: str = Field(default="")


class ABComparisonRead(ABComparisonCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sample_code: str = ""
    language: str = ""
    model_a_name: str = ""
    model_b_name: str = ""
    created_at: datetime


class TextEvalRequest(BaseModel):
    reference_transcript: str = Field(..., min_length=1)
    hypothesis_transcript: str = Field(..., min_length=1)
    language: str = Field(default="en")
    peak_dbfs: float = Field(default=-3.2, le=0.0)
    snr_db: float = Field(default=28.0)
    clipping_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    pause_ratio: float = Field(default=0.12, ge=0.0, le=1.0)
    speaking_rate_wpm: float = Field(default=148.0, gt=20.0)
    ttfa_ms: float = Field(default=240.0, ge=10.0)


class TextEvalResponse(BaseModel):
    wer: float
    cer: float
    mos_score: float
    prosody_score: float
    pronunciation_score: float
    defect_tags: list[str]
