from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VoiceModel(Base):
    __tablename__ = "voice_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    model_type: Mapped[str] = mapped_column(String(32), nullable=False)  # tts | asr | voice_agent
    version: Mapped[str] = mapped_column(String(40), nullable=False, default="1.0")
    languages: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    cost_per_1k_chars_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.015)
    target_latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=250)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    eval_runs: Mapped[list["EvalRun"]] = relationship(back_populates="model", cascade="all, delete-orphan")


class EvalDataset(Base):
    __tablename__ = "eval_datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(140), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="multilingual")
    domain: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    samples: Mapped[list["AudioSample"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")
    eval_runs: Mapped[list["EvalRun"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")


class AudioSample(Base):
    __tablename__ = "audio_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("eval_datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    sample_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    language: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # en | fr-CA | fa
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    reference_transcript: Mapped[str] = mapped_column(Text, nullable=False)
    acoustic_condition: Mapped[str] = mapped_column(String(40), nullable=False, default="clean")
    duration_sec: Mapped[float] = mapped_column(Float, nullable=False, default=4.5)
    sample_rate_hz: Mapped[int] = mapped_column(Integer, nullable=False, default=24000)
    peak_dbfs: Mapped[float] = mapped_column(Float, nullable=False, default=-3.2)
    snr_db: Mapped[float] = mapped_column(Float, nullable=False, default=28.0)
    clipping_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pause_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.12)
    speaking_rate_wpm: Mapped[float] = mapped_column(Float, nullable=False, default=148.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    dataset: Mapped["EvalDataset"] = relationship(back_populates="samples")
    metric_results: Mapped[list["MetricResult"]] = relationship(back_populates="sample", cascade="all, delete-orphan")


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("voice_models.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("eval_datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    mean_wer: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mean_cer: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mean_mos: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mean_prosody: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mean_pronunciation: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    latency_p50_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    latency_p95_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    defect_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    model: Mapped["VoiceModel"] = relationship(back_populates="eval_runs")
    dataset: Mapped["EvalDataset"] = relationship(back_populates="eval_runs")
    metric_results: Mapped[list["MetricResult"]] = relationship(back_populates="run", cascade="all, delete-orphan")


class MetricResult(Base):
    __tablename__ = "metric_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("eval_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    sample_id: Mapped[int] = mapped_column(ForeignKey("audio_samples.id", ondelete="CASCADE"), nullable=False, index=True)
    hypothesis_transcript: Mapped[str] = mapped_column(Text, nullable=False)
    wer: Mapped[float] = mapped_column(Float, nullable=False)
    cer: Mapped[float] = mapped_column(Float, nullable=False)
    mos_score: Mapped[float] = mapped_column(Float, nullable=False)
    prosody_score: Mapped[float] = mapped_column(Float, nullable=False)
    pronunciation_score: Mapped[float] = mapped_column(Float, nullable=False)
    ttfa_ms: Mapped[float] = mapped_column(Float, nullable=False)
    rtf: Mapped[float] = mapped_column(Float, nullable=False, default=0.18)
    defect_tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    run: Mapped["EvalRun"] = relationship(back_populates="metric_results")
    sample: Mapped["AudioSample"] = relationship(back_populates="metric_results")


class ABComparison(Base):
    __tablename__ = "ab_comparisons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    sample_id: Mapped[int] = mapped_column(ForeignKey("audio_samples.id", ondelete="CASCADE"), nullable=False, index=True)
    model_a_id: Mapped[int] = mapped_column(ForeignKey("voice_models.id", ondelete="CASCADE"), nullable=False, index=True)
    model_b_id: Mapped[int] = mapped_column(ForeignKey("voice_models.id", ondelete="CASCADE"), nullable=False, index=True)
    rater_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    rater_type: Mapped[str] = mapped_column(String(24), nullable=False, default="human")  # human | automated
    winner: Mapped[str] = mapped_column(String(8), nullable=False)  # A | B | tie
    naturalness_pref: Mapped[str] = mapped_column(String(8), nullable=False, default="tie")
    intelligibility_pref: Mapped[str] = mapped_column(String(8), nullable=False, default="tie")
    defect_tags_a: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    defect_tags_b: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    sample: Mapped["AudioSample"] = relationship()
    model_a: Mapped["VoiceModel"] = relationship(foreign_keys=[model_a_id])
    model_b: Mapped["VoiceModel"] = relationship(foreign_keys=[model_b_id])
