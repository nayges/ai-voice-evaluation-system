from __future__ import annotations

from collections import Counter
import csv
import io
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select, text
from sqlalchemy.orm import Session, joinedload

from backend.app.config import settings
from backend.app.database import get_db
from backend.app.models.entities import (
    ABComparison,
    AudioSample,
    EvalDataset,
    EvalRun,
    MetricResult,
    VoiceModel,
)
from backend.app.schemas.voice import (
    ABComparisonCreate,
    ABComparisonRead,
    AudioSampleCreate,
    AudioSampleRead,
    EvalDatasetCreate,
    EvalDatasetDetail,
    EvalDatasetRead,
    EvalRunCreate,
    EvalRunDetail,
    EvalRunRead,
    MetricResultRead,
    TextEvalRequest,
    TextEvalResponse,
    VoiceModelCreate,
    VoiceModelRead,
)
from backend.app.services.evaluation_engine import (
    VALID_DEFECT_TAGS,
    SignalMetrics,
    compute_cohens_kappa,
    compute_elo_leaderboard,
    compute_regression_diff,
    evaluate_sample,
    percentile,
)

router = APIRouter(prefix="/api", tags=["voice-evaluation"])


def _run_to_read(run: EvalRun) -> EvalRunRead:
    return EvalRunRead(
        id=run.id,
        name=run.name,
        model_id=run.model_id,
        model_name=run.model.name if run.model else "",
        dataset_id=run.dataset_id,
        dataset_name=run.dataset.name if run.dataset else "",
        status=run.status,
        notes=run.notes,
        mean_wer=run.mean_wer,
        mean_cer=run.mean_cer,
        mean_mos=run.mean_mos,
        mean_prosody=run.mean_prosody,
        mean_pronunciation=run.mean_pronunciation,
        latency_p50_ms=run.latency_p50_ms,
        latency_p95_ms=run.latency_p95_ms,
        defect_rate=run.defect_rate,
        sample_count=run.sample_count,
        created_at=run.created_at,
    )


def _ab_to_read(cmp: ABComparison) -> ABComparisonRead:
    return ABComparisonRead(
        id=cmp.id,
        sample_id=cmp.sample_id,
        sample_code=cmp.sample.sample_code if cmp.sample else "",
        language=cmp.sample.language if cmp.sample else "",
        model_a_id=cmp.model_a_id,
        model_a_name=cmp.model_a.name if cmp.model_a else "",
        model_b_id=cmp.model_b_id,
        model_b_name=cmp.model_b.name if cmp.model_b else "",
        rater_id=cmp.rater_id,
        rater_type=cmp.rater_type,
        winner=cmp.winner,
        naturalness_pref=cmp.naturalness_pref,
        intelligibility_pref=cmp.intelligibility_pref,
        defect_tags_a=list(cmp.defect_tags_a or []),
        defect_tags_b=list(cmp.defect_tags_b or []),
        rationale=cmp.rationale,
        created_at=cmp.created_at,
    )


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "app": settings.app_name, "version": settings.app_version}


@router.get("/overview")
def overview(db: Session = Depends(get_db)) -> dict:
    models = db.scalars(select(VoiceModel).order_by(VoiceModel.id)).all()
    datasets = db.scalars(select(EvalDataset).order_by(EvalDataset.id)).all()
    runs = db.scalars(
        select(EvalRun).options(joinedload(EvalRun.model), joinedload(EvalRun.dataset)).order_by(EvalRun.id)
    ).all()
    results = db.scalars(select(MetricResult).options(joinedload(MetricResult.sample))).all()
    comparisons = db.scalars(select(ABComparison).order_by(ABComparison.id)).all()

    model_dicts = [
        {"id": m.id, "name": m.name, "provider": m.provider, "model_type": m.model_type}
        for m in models
    ]
    cmp_dicts = [
        {
            "sample_id": c.sample_id,
            "model_a_id": c.model_a_id,
            "model_b_id": c.model_b_id,
            "winner": c.winner,
        }
        for c in comparisons
    ]
    leaderboard = compute_elo_leaderboard(model_dicts, cmp_dicts)
    kappa = compute_cohens_kappa(cmp_dicts)

    # Enrich leaderboard with mean MOS, WER, latency from latest runs per model
    runs_by_model: dict[int, list[EvalRun]] = {}
    for r in runs:
        runs_by_model.setdefault(r.model_id, []).append(r)

    enriched_leaderboard = []
    for entry in leaderboard:
        m_runs = runs_by_model.get(entry["model_id"], [])
        if m_runs:
            mean_mos = round(sum(r.mean_mos for r in m_runs) / len(m_runs), 2)
            mean_wer = round(sum(r.mean_wer for r in m_runs) / len(m_runs), 4)
            mean_pron = round(sum(r.mean_pronunciation for r in m_runs) / len(m_runs), 1)
            mean_pros = round(sum(r.mean_prosody for r in m_runs) / len(m_runs), 1)
            p95 = round(sum(r.latency_p95_ms for r in m_runs) / len(m_runs), 1)
        else:
            mean_mos = mean_wer = mean_pron = mean_pros = p95 = 0.0
        enriched_leaderboard.append(
            {
                **entry,
                "mean_mos": mean_mos,
                "mean_wer": mean_wer,
                "mean_pronunciation": mean_pron,
                "mean_prosody": mean_pros,
                "latency_p95_ms": p95,
            }
        )

    defect_counts: Counter[str] = Counter()
    lang_metrics: dict[str, list[MetricResult]] = {}
    for mr in results:
        for tag in mr.defect_tags or []:
            defect_counts[tag] += 1
        lang = mr.sample.language if mr.sample else "unknown"
        lang_metrics.setdefault(lang, []).append(mr)

    language_breakdown = []
    for lang, items in sorted(lang_metrics.items()):
        language_breakdown.append(
            {
                "language": lang,
                "sample_evaluations": len(items),
                "mean_wer": round(sum(i.wer for i in items) / len(items), 4),
                "mean_cer": round(sum(i.cer for i in items) / len(items), 4),
                "mean_mos": round(sum(i.mos_score for i in items) / len(items), 2),
                "latency_p50_ms": percentile([i.ttfa_ms for i in items], 50),
            }
        )

    avg_mos = round(sum(r.mean_mos for r in runs) / len(runs), 2) if runs else 0.0
    avg_wer = round(sum(r.mean_wer for r in runs) / len(runs), 4) if runs else 0.0
    avg_p95 = round(sum(r.latency_p95_ms for r in runs) / len(runs), 1) if runs else 0.0

    return {
        "kpis": {
            "total_models": len(models),
            "total_datasets": len(datasets),
            "total_runs": len(runs),
            "total_comparisons": len(comparisons),
            "avg_mos": avg_mos,
            "avg_wer": avg_wer,
            "avg_latency_p95_ms": avg_p95,
            "cohens_kappa": kappa["kappa"],
            "kappa_interpretation": kappa["interpretation"],
            "top_model": enriched_leaderboard[0]["model_name"] if enriched_leaderboard else None,
        },
        "leaderboard": enriched_leaderboard,
        "inter_rater_agreement": kappa,
        "defect_distribution": [
            {"defect": tag, "count": defect_counts.get(tag, 0)} for tag in VALID_DEFECT_TAGS
        ],
        "language_breakdown": language_breakdown,
    }


@router.get("/models", response_model=list[VoiceModelRead])
def list_models(db: Session = Depends(get_db)) -> list[VoiceModel]:
    return list(db.scalars(select(VoiceModel).order_by(VoiceModel.id)).all())


@router.post("/models", response_model=VoiceModelRead, status_code=201)
def create_model(payload: VoiceModelCreate, db: Session = Depends(get_db)) -> VoiceModel:
    existing = db.scalar(select(VoiceModel).where(VoiceModel.name == payload.name))
    if existing:
        raise HTTPException(status_code=409, detail=f"Voice model '{payload.name}' already exists.")
    model = VoiceModel(**payload.model_dump())
    db.add(model)
    db.commit()
    db.refresh(model)
    return model


@router.get("/models/{model_id}", response_model=VoiceModelRead)
def get_model(model_id: int, db: Session = Depends(get_db)) -> VoiceModel:
    model = db.get(VoiceModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Voice model not found.")
    return model


@router.get("/datasets", response_model=list[EvalDatasetRead])
def list_datasets(
    language: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[EvalDatasetRead]:
    stmt = select(EvalDataset).options(joinedload(EvalDataset.samples)).order_by(EvalDataset.id)
    if language and language != "all":
        stmt = stmt.where(EvalDataset.language == language)
    datasets = db.scalars(stmt).unique().all()
    return [
        EvalDatasetRead(
            id=d.id,
            name=d.name,
            description=d.description,
            language=d.language,
            domain=d.domain,
            sample_count=len(d.samples),
            created_at=d.created_at,
        )
        for d in datasets
    ]


@router.post("/datasets", response_model=EvalDatasetRead, status_code=201)
def create_dataset(payload: EvalDatasetCreate, db: Session = Depends(get_db)) -> EvalDatasetRead:
    existing = db.scalar(select(EvalDataset).where(EvalDataset.name == payload.name))
    if existing:
        raise HTTPException(status_code=409, detail=f"Dataset '{payload.name}' already exists.")
    ds = EvalDataset(**payload.model_dump())
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return EvalDatasetRead(
        id=ds.id,
        name=ds.name,
        description=ds.description,
        language=ds.language,
        domain=ds.domain,
        sample_count=0,
        created_at=ds.created_at,
    )


@router.get("/datasets/{dataset_id}", response_model=EvalDatasetDetail)
def get_dataset(
    dataset_id: int,
    language: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> EvalDatasetDetail:
    ds = db.scalar(
        select(EvalDataset).options(joinedload(EvalDataset.samples)).where(EvalDataset.id == dataset_id)
    )
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    samples = sorted(ds.samples, key=lambda s: s.id)
    if language and language != "all":
        samples = [s for s in samples if s.language == language]
    return EvalDatasetDetail(
        id=ds.id,
        name=ds.name,
        description=ds.description,
        language=ds.language,
        domain=ds.domain,
        sample_count=len(samples),
        created_at=ds.created_at,
        samples=[AudioSampleRead.model_validate(s) for s in samples],
    )


@router.post("/datasets/{dataset_id}/samples", response_model=AudioSampleRead, status_code=201)
def add_sample(dataset_id: int, payload: AudioSampleCreate, db: Session = Depends(get_db)) -> AudioSample:
    ds = db.get(EvalDataset, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    sample = AudioSample(dataset_id=dataset_id, **payload.model_dump())
    db.add(sample)
    db.commit()
    db.refresh(sample)
    return sample


@router.get("/runs", response_model=list[EvalRunRead])
def list_runs(db: Session = Depends(get_db)) -> list[EvalRunRead]:
    runs = db.scalars(
        select(EvalRun)
        .options(joinedload(EvalRun.model), joinedload(EvalRun.dataset))
        .order_by(EvalRun.id.desc())
    ).all()
    return [_run_to_read(r) for r in runs]


@router.get("/runs/compare")
def compare_runs(
    baseline_id: int = Query(...),
    candidate_id: int = Query(...),
    db: Session = Depends(get_db),
) -> dict:
    base = db.scalar(
        select(EvalRun)
        .options(joinedload(EvalRun.metric_results).joinedload(MetricResult.sample))
        .where(EvalRun.id == baseline_id)
    )
    cand = db.scalar(
        select(EvalRun)
        .options(joinedload(EvalRun.metric_results).joinedload(MetricResult.sample))
        .where(EvalRun.id == candidate_id)
    )
    if not base or not cand:
        raise HTTPException(status_code=404, detail="Baseline or candidate run not found.")

    base_map = {mr.sample_id: mr for mr in base.metric_results}
    cand_map = {mr.sample_id: mr for mr in cand.metric_results}
    common_ids = sorted(set(base_map.keys()) & set(cand_map.keys()))

    per_sample = []
    for sid in common_ids:
        b = base_map[sid]
        c = cand_map[sid]
        per_sample.append(
            {
                "sample_id": sid,
                "sample_code": b.sample.sample_code if b.sample else str(sid),
                "language": b.sample.language if b.sample else "",
                "baseline_wer": b.wer,
                "candidate_wer": c.wer,
                "wer_delta": round(c.wer - b.wer, 4),
                "baseline_mos": b.mos_score,
                "candidate_mos": c.mos_score,
                "mos_delta": round(c.mos_score - b.mos_score, 2),
                "baseline_ttfa_ms": b.ttfa_ms,
                "candidate_ttfa_ms": c.ttfa_ms,
                "ttfa_delta_ms": round(c.ttfa_ms - b.ttfa_ms, 1),
            }
        )

    return compute_regression_diff(
        baseline={
            "id": base.id,
            "name": base.name,
            "mean_wer": base.mean_wer,
            "mean_cer": base.mean_cer,
            "mean_mos": base.mean_mos,
            "mean_prosody": base.mean_prosody,
            "mean_pronunciation": base.mean_pronunciation,
            "latency_p50_ms": base.latency_p50_ms,
            "latency_p95_ms": base.latency_p95_ms,
            "defect_rate": base.defect_rate,
        },
        candidate={
            "id": cand.id,
            "name": cand.name,
            "mean_wer": cand.mean_wer,
            "mean_cer": cand.mean_cer,
            "mean_mos": cand.mean_mos,
            "mean_prosody": cand.mean_prosody,
            "mean_pronunciation": cand.mean_pronunciation,
            "latency_p50_ms": cand.latency_p50_ms,
            "latency_p95_ms": cand.latency_p95_ms,
            "defect_rate": cand.defect_rate,
        },
        per_sample_pairs=per_sample,
    )


@router.post("/runs", response_model=EvalRunDetail, status_code=201)
def create_run(payload: EvalRunCreate, db: Session = Depends(get_db)) -> EvalRunDetail:
    model = db.get(VoiceModel, payload.model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Voice model not found.")
    dataset = db.scalar(
        select(EvalDataset).options(joinedload(EvalDataset.samples)).where(EvalDataset.id == payload.dataset_id)
    )
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    if not dataset.samples:
        raise HTTPException(status_code=400, detail="Dataset has no audio samples to evaluate.")

    sample_by_id = {s.id: s for s in dataset.samples}
    submitted_by_id = {item.sample_id: item for item in payload.samples}

    run = EvalRun(
        name=payload.name,
        model_id=model.id,
        dataset_id=dataset.id,
        status="completed",
        notes=payload.notes,
    )
    db.add(run)
    db.flush()

    wers, cers, mosses, prosodies, prons, latencies = [], [], [], [], [], []
    defect_samples = 0
    created_results: list[MetricResult] = []

    target_samples = (
        [sample_by_id[s_id] for s_id in submitted_by_id if s_id in sample_by_id]
        if submitted_by_id
        else sorted(dataset.samples, key=lambda s: s.id)
    )
    if not target_samples:
        raise HTTPException(status_code=400, detail="No submitted sample_ids belong to the selected dataset.")

    for idx, sample in enumerate(target_samples):
        if sample.id in submitted_by_id:
            item = submitted_by_id[sample.id]
            hyp = item.hypothesis_transcript
            ttfa = item.ttfa_ms
            rtf = item.rtf
        else:
            # Deterministic baseline evaluation when no custom hypothesis overrides are provided
            hyp = sample.reference_transcript
            ttfa = float(model.target_latency_ms + (idx % 4) * 18)
            rtf = 0.16

        ev = evaluate_sample(
            reference=sample.reference_transcript,
            hypothesis=hyp,
            language=sample.language,
            signal=SignalMetrics(
                peak_dbfs=sample.peak_dbfs,
                snr_db=sample.snr_db,
                clipping_ratio=sample.clipping_ratio,
                pause_ratio=sample.pause_ratio,
                speaking_rate_wpm=sample.speaking_rate_wpm,
            ),
            ttfa_ms=ttfa,
        )
        mr = MetricResult(
            run_id=run.id,
            sample_id=sample.id,
            hypothesis_transcript=hyp,
            wer=ev.wer,
            cer=ev.cer,
            mos_score=ev.mos_score,
            prosody_score=ev.prosody_score,
            pronunciation_score=ev.pronunciation_score,
            ttfa_ms=round(ttfa, 1),
            rtf=rtf,
            defect_tags=ev.defect_tags,
        )
        db.add(mr)
        created_results.append(mr)
        wers.append(ev.wer)
        cers.append(ev.cer)
        mosses.append(ev.mos_score)
        prosodies.append(ev.prosody_score)
        prons.append(ev.pronunciation_score)
        latencies.append(ttfa)
        if ev.defect_tags:
            defect_samples += 1

    n = len(target_samples)
    run.mean_wer = round(sum(wers) / n, 4)
    run.mean_cer = round(sum(cers) / n, 4)
    run.mean_mos = round(sum(mosses) / n, 2)
    run.mean_prosody = round(sum(prosodies) / n, 1)
    run.mean_pronunciation = round(sum(prons) / n, 1)
    run.latency_p50_ms = percentile(latencies, 50)
    run.latency_p95_ms = percentile(latencies, 95)
    run.defect_rate = round(defect_samples / n, 4)
    run.sample_count = n

    db.commit()
    db.refresh(run)

    return get_run(run.id, db)


@router.get("/runs/{run_id}", response_model=EvalRunDetail)
def get_run(run_id: int, db: Session = Depends(get_db)) -> EvalRunDetail:
    run = db.scalar(
        select(EvalRun)
        .options(
            joinedload(EvalRun.model),
            joinedload(EvalRun.dataset),
            joinedload(EvalRun.metric_results).joinedload(MetricResult.sample),
        )
        .where(EvalRun.id == run_id)
    )
    if not run:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")

    base_read = _run_to_read(run)
    metric_reads = [
        MetricResultRead(
            id=mr.id,
            run_id=mr.run_id,
            sample_id=mr.sample_id,
            sample_code=mr.sample.sample_code if mr.sample else "",
            language=mr.sample.language if mr.sample else "",
            reference_transcript=mr.sample.reference_transcript if mr.sample else "",
            hypothesis_transcript=mr.hypothesis_transcript,
            wer=mr.wer,
            cer=mr.cer,
            mos_score=mr.mos_score,
            prosody_score=mr.prosody_score,
            pronunciation_score=mr.pronunciation_score,
            ttfa_ms=mr.ttfa_ms,
            rtf=mr.rtf,
            defect_tags=list(mr.defect_tags or []),
            created_at=mr.created_at,
        )
        for mr in sorted(run.metric_results, key=lambda x: x.id)
    ]
    return EvalRunDetail(**base_read.model_dump(), metric_results=metric_reads)


@router.get("/ab/leaderboard")
def ab_leaderboard(db: Session = Depends(get_db)) -> dict:
    models = db.scalars(select(VoiceModel).order_by(VoiceModel.id)).all()
    comparisons = db.scalars(select(ABComparison).order_by(ABComparison.id)).all()
    model_dicts = [
        {"id": m.id, "name": m.name, "provider": m.provider, "model_type": m.model_type}
        for m in models
    ]
    cmp_dicts = [
        {
            "sample_id": c.sample_id,
            "model_a_id": c.model_a_id,
            "model_b_id": c.model_b_id,
            "winner": c.winner,
        }
        for c in comparisons
    ]
    return {
        "leaderboard": compute_elo_leaderboard(model_dicts, cmp_dicts),
        "inter_rater_agreement": compute_cohens_kappa(cmp_dicts),
        "total_comparisons": len(comparisons),
    }


@router.get("/ab/comparisons", response_model=list[ABComparisonRead])
def list_comparisons(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[ABComparisonRead]:
    cmps = db.scalars(
        select(ABComparison)
        .options(
            joinedload(ABComparison.sample),
            joinedload(ABComparison.model_a),
            joinedload(ABComparison.model_b),
        )
        .order_by(ABComparison.id.desc())
        .limit(limit)
    ).all()
    return [_ab_to_read(c) for c in cmps]


@router.post("/ab/comparisons", response_model=ABComparisonRead, status_code=201)
def create_comparison(payload: ABComparisonCreate, db: Session = Depends(get_db)) -> ABComparisonRead:
    if payload.model_a_id == payload.model_b_id:
        raise HTTPException(status_code=400, detail="Model A and Model B must be distinct.")
    if not db.get(AudioSample, payload.sample_id):
        raise HTTPException(status_code=404, detail="Audio sample not found.")
    if not db.get(VoiceModel, payload.model_a_id) or not db.get(VoiceModel, payload.model_b_id):
        raise HTTPException(status_code=404, detail="Model A or Model B not found.")

    cmp = ABComparison(**payload.model_dump())
    db.add(cmp)
    db.commit()
    loaded = db.scalar(
        select(ABComparison)
        .options(
            joinedload(ABComparison.sample),
            joinedload(ABComparison.model_a),
            joinedload(ABComparison.model_b),
        )
        .where(ABComparison.id == cmp.id)
    )
    return _ab_to_read(loaded)


@router.get("/ab/next-pair")
def next_blind_pair(
    offset: int = Query(default=0, ge=0),
    language: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    stmt = select(AudioSample).order_by(AudioSample.id)
    if language and language != "all":
        stmt = stmt.where(AudioSample.language == language)
    samples = db.scalars(stmt).all()
    models = db.scalars(select(VoiceModel).order_by(VoiceModel.id)).all()
    if not samples or len(models) < 2:
        raise HTTPException(status_code=404, detail="Not enough samples or models for A/B pairing.")

    sample = samples[offset % len(samples)]
    model_a = models[offset % len(models)]
    model_b = models[(offset + 1 + (offset // len(models))) % len(models)]
    if model_a.id == model_b.id:
        model_b = models[(offset + 1) % len(models)]

    # Pull latest metric results for this sample + model if available
    res_a = db.scalar(
        select(MetricResult)
        .join(EvalRun)
        .where(MetricResult.sample_id == sample.id, EvalRun.model_id == model_a.id)
        .order_by(MetricResult.id.desc())
    )
    res_b = db.scalar(
        select(MetricResult)
        .join(EvalRun)
        .where(MetricResult.sample_id == sample.id, EvalRun.model_id == model_b.id)
        .order_by(MetricResult.id.desc())
    )

    return {
        "sample": AudioSampleRead.model_validate(sample).model_dump(),
        "model_a": {
            "id": model_a.id,
            "name": model_a.name,
            "provider": model_a.provider,
            "hypothesis_transcript": res_a.hypothesis_transcript if res_a else sample.reference_transcript,
            "wer": res_a.wer if res_a else 0.0,
            "mos_score": res_a.mos_score if res_a else 4.2,
            "ttfa_ms": res_a.ttfa_ms if res_a else float(model_a.target_latency_ms),
            "defect_tags": list(res_a.defect_tags) if res_a else [],
        },
        "model_b": {
            "id": model_b.id,
            "name": model_b.name,
            "provider": model_b.provider,
            "hypothesis_transcript": res_b.hypothesis_transcript if res_b else sample.reference_transcript,
            "wer": res_b.wer if res_b else 0.0,
            "mos_score": res_b.mos_score if res_b else 4.0,
            "ttfa_ms": res_b.ttfa_ms if res_b else float(model_b.target_latency_ms),
            "defect_tags": list(res_b.defect_tags) if res_b else [],
        },
        "valid_defect_tags": list(VALID_DEFECT_TAGS),
    }


@router.post("/evaluate/text", response_model=TextEvalResponse)
def evaluate_text(payload: TextEvalRequest) -> TextEvalResponse:
    ev = evaluate_sample(
        reference=payload.reference_transcript,
        hypothesis=payload.hypothesis_transcript,
        language=payload.language,
        signal=SignalMetrics(
            peak_dbfs=payload.peak_dbfs,
            snr_db=payload.snr_db,
            clipping_ratio=payload.clipping_ratio,
            pause_ratio=payload.pause_ratio,
            speaking_rate_wpm=payload.speaking_rate_wpm,
        ),
        ttfa_ms=payload.ttfa_ms,
    )
    return TextEvalResponse(
        wer=ev.wer,
        cer=ev.cer,
        mos_score=ev.mos_score,
        prosody_score=ev.prosody_score,
        pronunciation_score=ev.pronunciation_score,
        defect_tags=ev.defect_tags,
    )


@router.get("/export/runs/{run_id}")
def export_run(
    run_id: int,
    format: Literal["json", "csv"] = Query(default="json"),
    db: Session = Depends(get_db),
) -> Response:
    detail = get_run(run_id, db)
    if format == "json":
        return JSONResponse(content=detail.model_dump(mode="json"))

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "run_id",
            "run_name",
            "model_name",
            "sample_code",
            "language",
            "wer",
            "cer",
            "mos_score",
            "prosody_score",
            "pronunciation_score",
            "ttfa_ms",
            "rtf",
            "defect_tags",
        ]
    )
    for mr in detail.metric_results:
        writer.writerow(
            [
                detail.id,
                detail.name,
                detail.model_name,
                mr.sample_code,
                mr.language,
                mr.wer,
                mr.cer,
                mr.mos_score,
                mr.prosody_score,
                mr.pronunciation_score,
                mr.ttfa_ms,
                mr.rtf,
                ";".join(mr.defect_tags),
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="voice-eval-run-{run_id}.csv"'},
    )


@router.get("/export/leaderboard")
def export_leaderboard(
    format: Literal["json", "csv"] = Query(default="json"),
    db: Session = Depends(get_db),
) -> Response:
    data = overview(db)
    if format == "json":
        return JSONResponse(
            content={
                "leaderboard": data["leaderboard"],
                "inter_rater_agreement": data["inter_rater_agreement"],
            }
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "model_id",
            "model_name",
            "provider",
            "model_type",
            "elo_rating",
            "win_rate",
            "wins",
            "losses",
            "ties",
            "mean_mos",
            "mean_wer",
            "latency_p95_ms",
        ]
    )
    for row in data["leaderboard"]:
        writer.writerow(
            [
                row["model_id"],
                row["model_name"],
                row["provider"],
                row["model_type"],
                row["elo_rating"],
                row["win_rate"],
                row["wins"],
                row["losses"],
                row["ties"],
                row["mean_mos"],
                row["mean_wer"],
                row["latency_p95_ms"],
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="voice-eval-leaderboard.csv"'},
    )
