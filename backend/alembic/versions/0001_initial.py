"""Initial voice evaluation schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-20
"""

from alembic import op
import sqlalchemy as sa


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "voice_models",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False, unique=True),
        sa.Column("provider", sa.String(80), nullable=False),
        sa.Column("model_type", sa.String(32), nullable=False),
        sa.Column("version", sa.String(40), nullable=False),
        sa.Column("languages", sa.JSON(), nullable=False),
        sa.Column("cost_per_1k_chars_usd", sa.Float(), nullable=False),
        sa.Column("target_latency_ms", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_voice_models_name", "voice_models", ["name"], unique=True)

    op.create_table(
        "eval_datasets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(140), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("language", sa.String(32), nullable=False),
        sa.Column("domain", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_eval_datasets_name", "eval_datasets", ["name"], unique=True)

    op.create_table(
        "audio_samples",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dataset_id", sa.Integer(), sa.ForeignKey("eval_datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sample_code", sa.String(64), nullable=False),
        sa.Column("language", sa.String(16), nullable=False),
        sa.Column("prompt_text", sa.Text(), nullable=False),
        sa.Column("reference_transcript", sa.Text(), nullable=False),
        sa.Column("acoustic_condition", sa.String(40), nullable=False),
        sa.Column("duration_sec", sa.Float(), nullable=False),
        sa.Column("sample_rate_hz", sa.Integer(), nullable=False),
        sa.Column("peak_dbfs", sa.Float(), nullable=False),
        sa.Column("snr_db", sa.Float(), nullable=False),
        sa.Column("clipping_ratio", sa.Float(), nullable=False),
        sa.Column("pause_ratio", sa.Float(), nullable=False),
        sa.Column("speaking_rate_wpm", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audio_samples_dataset_id", "audio_samples", ["dataset_id"])
    op.create_index("ix_audio_samples_language", "audio_samples", ["language"])

    op.create_table(
        "eval_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("model_id", sa.Integer(), sa.ForeignKey("voice_models.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dataset_id", sa.Integer(), sa.ForeignKey("eval_datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("mean_wer", sa.Float(), nullable=False),
        sa.Column("mean_cer", sa.Float(), nullable=False),
        sa.Column("mean_mos", sa.Float(), nullable=False),
        sa.Column("mean_prosody", sa.Float(), nullable=False),
        sa.Column("mean_pronunciation", sa.Float(), nullable=False),
        sa.Column("latency_p50_ms", sa.Float(), nullable=False),
        sa.Column("latency_p95_ms", sa.Float(), nullable=False),
        sa.Column("defect_rate", sa.Float(), nullable=False),
        sa.Column("sample_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_eval_runs_model_id", "eval_runs", ["model_id"])
    op.create_index("ix_eval_runs_dataset_id", "eval_runs", ["dataset_id"])

    op.create_table(
        "metric_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("eval_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sample_id", sa.Integer(), sa.ForeignKey("audio_samples.id", ondelete="CASCADE"), nullable=False),
        sa.Column("hypothesis_transcript", sa.Text(), nullable=False),
        sa.Column("wer", sa.Float(), nullable=False),
        sa.Column("cer", sa.Float(), nullable=False),
        sa.Column("mos_score", sa.Float(), nullable=False),
        sa.Column("prosody_score", sa.Float(), nullable=False),
        sa.Column("pronunciation_score", sa.Float(), nullable=False),
        sa.Column("ttfa_ms", sa.Float(), nullable=False),
        sa.Column("rtf", sa.Float(), nullable=False),
        sa.Column("defect_tags", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_metric_results_run_id", "metric_results", ["run_id"])
    op.create_index("ix_metric_results_sample_id", "metric_results", ["sample_id"])

    op.create_table(
        "ab_comparisons",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sample_id", sa.Integer(), sa.ForeignKey("audio_samples.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_a_id", sa.Integer(), sa.ForeignKey("voice_models.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_b_id", sa.Integer(), sa.ForeignKey("voice_models.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rater_id", sa.String(80), nullable=False),
        sa.Column("rater_type", sa.String(24), nullable=False),
        sa.Column("winner", sa.String(8), nullable=False),
        sa.Column("naturalness_pref", sa.String(8), nullable=False),
        sa.Column("intelligibility_pref", sa.String(8), nullable=False),
        sa.Column("defect_tags_a", sa.JSON(), nullable=False),
        sa.Column("defect_tags_b", sa.JSON(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ab_comparisons_sample_id", "ab_comparisons", ["sample_id"])
    op.create_index("ix_ab_comparisons_rater_id", "ab_comparisons", ["rater_id"])


def downgrade() -> None:
    op.drop_table("ab_comparisons")
    op.drop_table("metric_results")
    op.drop_table("eval_runs")
    op.drop_table("audio_samples")
    op.drop_table("eval_datasets")
    op.drop_table("voice_models")
