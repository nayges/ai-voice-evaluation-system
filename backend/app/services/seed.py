"""Idempotent multilingual seed script for AI Voice Evaluation System."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal
from backend.app.models.entities import (
    ABComparison,
    AudioSample,
    EvalDataset,
    EvalRun,
    MetricResult,
    VoiceModel,
)
from backend.app.services.evaluation_engine import SignalMetrics, evaluate_sample, percentile


def _synthetic_hypothesis(reference: str, language: str, model_name: str, sample_idx: int) -> tuple[str, float, float]:
    """Produce deterministic realistic model hypotheses & latency profiles for seeding."""
    words = reference.split()
    if "NovaVoice" in model_name:
        # High accuracy, low latency
        hyp = reference if sample_idx % 4 != 3 else " ".join(words[:-1] + [words[-1].rstrip(".,!?")])
        if sample_idx % 5 == 4 and len(words) > 4:
            hyp_words = words.copy()
            hyp_words[2] = hyp_words[2][:-1] if len(hyp_words[2]) > 3 else hyp_words[2]
            hyp = " ".join(hyp_words)
        return hyp, 210.0 + (sample_idx % 4) * 28.0, 0.14
    if "PolyglotVoice" in model_name:
        # Strong multilingual, slightly higher latency
        if sample_idx % 3 == 2 and len(words) > 4:
            hyp_words = words.copy()
            hyp_words[-2] = "err" if language == "en" else ("euh" if language.startswith("fr") else "ام")
            hyp = " ".join(hyp_words)
        else:
            hyp = reference
        return hyp, 295.0 + (sample_idx % 5) * 35.0, 0.19
    if "ClarityASR" in model_name:
        # Good ASR, occasional word substitution under noise
        if sample_idx % 2 == 1 and len(words) > 3:
            hyp_words = words.copy()
            hyp_words[1] = hyp_words[1] + "s" if language != "fa" else "این"
            hyp = " ".join(hyp_words)
        else:
            hyp = reference
        return hyp, 390.0 + (sample_idx % 4) * 45.0, 0.24
    # EdgeTTS Compact: very fast, higher error rate on complex / Persian / noisy samples
    if len(words) > 3 and (language == "fa" or sample_idx % 2 == 0):
        hyp_words = words.copy()
        hyp_words[0] = hyp_words[0][:-1] if len(hyp_words[0]) > 3 else "uh"
        if len(hyp_words) > 4:
            hyp_words[3] = "um" if language != "fa" else "خب"
        hyp = " ".join(hyp_words)
    else:
        hyp = reference
    return hyp, 145.0 + (sample_idx % 3) * 22.0, 0.11


def seed_database(db: Session) -> dict[str, int]:
    """Populate database with multilingual voice models, datasets, runs, and A/B comparisons if empty."""
    existing_models = db.scalars(select(VoiceModel)).all()
    if existing_models:
        return {"models": len(existing_models), "seeded": 0}

    models = [
        VoiceModel(
            name="NovaVoice Pro v2.4",
            provider="NovaSpeech",
            model_type="tts",
            version="2.4.1",
            languages=["en", "fr-CA", "fa"],
            cost_per_1k_chars_usd=0.015,
            target_latency_ms=240,
            description="High-naturalness multilingual neural TTS tuned for conversational voice agents.",
        ),
        VoiceModel(
            name="PolyglotVoice Neural v1.8",
            provider="PolyglotAI",
            model_type="voice_agent",
            version="1.8.0",
            languages=["en", "fr-CA", "fa"],
            cost_per_1k_chars_usd=0.022,
            target_latency_ms=320,
            description="End-to-end speech-to-speech voice agent model with strong Canadian French and Persian prosody.",
        ),
        VoiceModel(
            name="ClarityASR Whisper-L3",
            provider="OpenAudio",
            model_type="asr",
            version="3.0-large",
            languages=["en", "fr-CA", "fa"],
            cost_per_1k_chars_usd=0.008,
            target_latency_ms=410,
            description="Multilingual automatic speech recognition model optimized for noisy telephony channels.",
        ),
        VoiceModel(
            name="EdgeTTS Compact v3",
            provider="EdgeLabs",
            model_type="tts",
            version="3.0-mini",
            languages=["en", "fr-CA"],
            cost_per_1k_chars_usd=0.006,
            target_latency_ms=160,
            description="Ultra-low-latency compact TTS model for cost-sensitive real-time streaming.",
        ),
    ]
    db.add_all(models)
    db.flush()

    ds_multi = EvalDataset(
        name="Multilingual Voice Agent Benchmark v1",
        description="Balanced 12-sample benchmark across English, Quebec French (fr-CA), and Persian (fa) under clean and noisy conditions.",
        language="multilingual",
        domain="customer-support",
    )
    ds_fr = EvalDataset(
        name="Quebec French Telephony Suite",
        description="Canadian French telephony prompts testing numbers, appointment dates, and natural liaison.",
        language="fr-CA",
        domain="telephony",
    )
    ds_fa = EvalDataset(
        name="Persian Conversational Clarity Suite",
        description="Conversational Persian utterances evaluating ZWNJ handling, politeness registers, and healthcare scheduling.",
        language="fa",
        domain="healthcare",
    )
    db.add_all([ds_multi, ds_fr, ds_fa])
    db.flush()

    multi_samples_spec = [
        ("EN-001", "en", "Confirm appointment reschedule for Tuesday morning.", "Your dental appointment has been rescheduled to Tuesday at ten thirty in the morning.", "clean", 4.2, -3.1, 31.0, 0.0, 0.11, 146.0),
        ("EN-002", "en", "Read order tracking number clearly over phone.", "Your tracking number is four eight two nine zero one and delivery arrives tomorrow.", "telephony_8khz", 4.8, -1.8, 19.5, 0.004, 0.14, 152.0),
        ("EN-003", "en", "Apologize for billing delay in a busy cafe.", "I apologize for the billing delay and I have applied a twenty dollar credit to your account.", "cafe_noise", 5.1, -2.4, 13.8, 0.002, 0.16, 158.0),
        ("EN-004", "en", "Deliver urgent flight gate change alert.", "Attention passengers your flight to Montreal now boards at gate twenty four.", "reverberant", 4.4, -0.2, 22.0, 0.021, 0.13, 165.0),
        ("FR-001", "fr-CA", "Confirmer le rendez-vous à la clinique.", "Bonjour votre rendez-vous à la clinique de Montréal est confirmé pour jeudi matin à neuf heures.", "clean", 4.9, -3.4, 30.2, 0.0, 0.12, 144.0),
        ("FR-002", "fr-CA", "Vérifier l'adresse de livraison au Québec.", "Pouvez-vous confirmer que la livraison doit être envoyée au deux cent quarante rue Sainte-Catherine.", "telephony_8khz", 5.3, -2.1, 18.4, 0.003, 0.21, 150.0),
        ("FR-003", "fr-CA", "Expliquer le remboursement sur la facture.", "Le remboursement de quarante-cinq dollars apparaîtra sur votre relevé d'ici trois jours ouvrables.", "cafe_noise", 5.0, -2.8, 14.2, 0.001, 0.15, 149.0),
        ("FR-004", "fr-CA", "Annoncer l'horaire d'hiver du service client.", "Notre service à la clientèle est ouvert du lundi au vendredi de huit heures à dix-huit heures.", "clean", 4.6, -3.0, 29.0, 0.0, 0.10, 142.0),
        ("FA-001", "fa", "تایید زمان نوبت پزشک برای فردا صبح.", "سلام نوبت پزشک شما برای فردا ساعت ده صبح در کلینیک مرکزی تایید شد.", "clean", 4.5, -3.2, 30.5, 0.0, 0.12, 145.0),
        ("FA-002", "fa", "اعلام شماره پیگیری سفارش تلفنی.", "شماره پیگیری سفارش شما چهار پنج هشت دو است و بسته تا فردا عصر می رسد.", "telephony_8khz", 5.2, -1.9, 17.6, 0.005, 0.22, 151.0),
        ("FA-003", "fa", "راهنمایی مشتری برای تغییر رمز عبور.", "برای تغییر رمز عبور وارد بخش تنظیمات حساب شوید و کد پیامکی را وارد کنید.", "cafe_noise", 5.4, -2.5, 14.5, 0.002, 0.18, 140.0),
        ("FA-004", "fa", "پاسخگویی سریع در شرایط شلوغ.", "ممنون از تماس شما همکاران ما ظرف دو ساعت آینده با شما تماس می گیرند.", "reverberant", 4.7, -2.9, 21.0, 0.001, 0.29, 138.0),
    ]

    fr_samples_spec = [
        ("FRT-001", "fr-CA", "Confirmer le numéro de dossier.", "Votre numéro de dossier est le sept huit quatre deux neuf.", "telephony_8khz", 3.9, -2.5, 20.5, 0.0, 0.13, 146.0),
        ("FRT-002", "fr-CA", "Informer sur le délai d'attente.", "Le temps d'attente estimé est de quatre minutes merci de rester en ligne.", "telephony_8khz", 4.3, -2.2, 19.2, 0.002, 0.15, 149.0),
        ("FRT-003", "fr-CA", "Proposer un rappel automatique.", "Si vous préférez un rappel automatique appuyez sur la touche deux maintenant.", "clean", 4.1, -3.1, 28.8, 0.0, 0.11, 147.0),
        ("FRT-004", "fr-CA", "Clôturer l'appel courtoisement.", "Merci d'avoir appelé notre équipe et passez une excellente journée à Québec.", "clean", 4.0, -3.3, 30.0, 0.0, 0.10, 144.0),
    ]

    fa_samples_spec = [
        ("FAC-001", "fa", "یادآوری مصرف دارو پس از غذا.", "لطفا یادتان باشد داروی تجویز شده را پس از وعده شام مصرف کنید.", "clean", 4.4, -3.0, 29.8, 0.0, 0.12, 146.0),
        ("FAC-002", "fa", "هماهنگی برای آزمایش خون صبحگاهی.", "برای آزمایش خون فردا لازم است از هشت ساعت قبل ناشتا باشید.", "clean", 4.2, -3.2, 30.1, 0.0, 0.11, 145.0),
        ("FAC-003", "fa", "تغییر ساعت جلسه مشاوره آنلاین.", "جلسه مشاوره آنلاین شما به ساعت چهار بعدازظهر پنجشنبه منتقل شد.", "telephony_8khz", 4.6, -2.0, 18.8, 0.003, 0.16, 150.0),
        ("FAC-004", "fa", "ارسال نسخه الکترونیکی به داروخانه.", "نسخه الکترونیکی شما با موفقیت برای داروخانه نزدیک منزل ارسال شد.", "clean", 4.3, -3.1, 29.2, 0.0, 0.12, 148.0),
    ]

    def _make_samples(dataset_id: int, specs: list[tuple]) -> list[AudioSample]:
        created = []
        for code, lang, prompt, ref, cond, dur, peak, snr, clip, pause, wpm in specs:
            created.append(
                AudioSample(
                    dataset_id=dataset_id,
                    sample_code=code,
                    language=lang,
                    prompt_text=prompt,
                    reference_transcript=ref,
                    acoustic_condition=cond,
                    duration_sec=dur,
                    sample_rate_hz=8000 if cond == "telephony_8khz" else 24000,
                    peak_dbfs=peak,
                    snr_db=snr,
                    clipping_ratio=clip,
                    pause_ratio=pause,
                    speaking_rate_wpm=wpm,
                )
            )
        return created

    multi_samples = _make_samples(ds_multi.id, multi_samples_spec)
    fr_samples = _make_samples(ds_fr.id, fr_samples_spec)
    fa_samples = _make_samples(ds_fa.id, fa_samples_spec)
    db.add_all(multi_samples + fr_samples + fa_samples)
    db.flush()

    def _create_seeded_run(name: str, model: VoiceModel, dataset: EvalDataset, samples: list[AudioSample], notes: str, extra_latency: float = 0.0) -> EvalRun:
        run = EvalRun(name=name, model_id=model.id, dataset_id=dataset.id, status="completed", notes=notes)
        db.add(run)
        db.flush()

        wers, cers, mosses, prosodies, prons, latencies = [], [], [], [], [], []
        defect_samples = 0
        for idx, sample in enumerate(samples):
            hyp, ttfa, rtf = _synthetic_hypothesis(sample.reference_transcript, sample.language, model.name, idx)
            ttfa += extra_latency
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
            wers.append(ev.wer)
            cers.append(ev.cer)
            mosses.append(ev.mos_score)
            prosodies.append(ev.prosody_score)
            prons.append(ev.pronunciation_score)
            latencies.append(ttfa)
            if ev.defect_tags:
                defect_samples += 1

        n = len(samples)
        run.mean_wer = round(sum(wers) / n, 4)
        run.mean_cer = round(sum(cers) / n, 4)
        run.mean_mos = round(sum(mosses) / n, 2)
        run.mean_prosody = round(sum(prosodies) / n, 1)
        run.mean_pronunciation = round(sum(prons) / n, 1)
        run.latency_p50_ms = percentile(latencies, 50)
        run.latency_p95_ms = percentile(latencies, 95)
        run.defect_rate = round(defect_samples / n, 4)
        run.sample_count = n
        return run

    m_nova, m_poly, m_asr, m_edge = models
    _create_seeded_run("NovaVoice v2.4 — Multilingual Baseline", m_nova, ds_multi, multi_samples, "Production candidate on EN/FR-CA/FA benchmark.")
    _create_seeded_run("PolyglotVoice v1.8 — Multilingual Eval", m_poly, ds_multi, multi_samples, "Speech-to-speech evaluation across 12 multilingual prompts.")
    _create_seeded_run("ClarityASR v3 — Multilingual Eval", m_asr, ds_multi, multi_samples, "Noisy telephony & clean ASR baseline.")
    _create_seeded_run("EdgeTTS v3 — Low-Latency Baseline", m_edge, ds_multi, multi_samples, "Fast streaming compact baseline for regression tracking.")
    _create_seeded_run("NovaVoice v2.4 — Quebec French Telephony", m_nova, ds_fr, fr_samples, "Focused fr-CA telephony liaison and number clarity check.")
    _create_seeded_run("PolyglotVoice v1.8 — Persian Clarity", m_poly, ds_fa, fa_samples, "Focused Persian healthcare scheduling clarity check.")

    # Blind A/B comparisons with overlapping pairs across raters for genuine Cohen's kappa
    ab_specs = [
        (multi_samples[0].id, m_nova.id, m_poly.id, "rater_nina", "human", "A", "A", "A", [], ["hesitation"], "NovaVoice sounds crisper with cleaner pacing."),
        (multi_samples[0].id, m_nova.id, m_poly.id, "rater_alex", "human", "A", "A", "tie", [], [], "Model A has stronger natural inflection."),
        (multi_samples[1].id, m_nova.id, m_edge.id, "rater_nina", "human", "A", "A", "A", [], ["robotic"], "EdgeTTS sounded flat on digits."),
        (multi_samples[1].id, m_nova.id, m_edge.id, "rater_alex", "human", "A", "A", "A", [], ["robotic"], "Clear intelligibility advantage for Model A."),
        (multi_samples[2].id, m_poly.id, m_asr.id, "rater_nina", "human", "A", "A", "tie", ["background_noise"], ["background_noise"], "PolyglotVoice preserved tone better in cafe noise."),
        (multi_samples[2].id, m_poly.id, m_asr.id, "auto_judge_v1", "automated", "A", "A", "A", [], ["background_noise"], "Higher composite MOS and lower WER."),
        (multi_samples[4].id, m_nova.id, m_poly.id, "rater_nina", "human", "B", "B", "tie", [], [], "PolyglotVoice had more authentic Quebec French rhythm."),
        (multi_samples[4].id, m_nova.id, m_poly.id, "rater_alex", "human", "B", "B", "B", [], [], "More natural fr-CA liaison on Model B."),
        (multi_samples[5].id, m_poly.id, m_edge.id, "rater_nina", "human", "A", "A", "A", [], ["mispronunciation"], "EdgeTTS mispronounced Sainte-Catherine."),
        (multi_samples[5].id, m_poly.id, m_edge.id, "auto_judge_v1", "automated", "A", "A", "A", [], ["mispronunciation"], "Lower CER on French street name."),
        (multi_samples[6].id, m_nova.id, m_asr.id, "rater_nina", "human", "A", "A", "A", [], ["background_noise"], "Cleaner vocal separation under cafe noise."),
        (multi_samples[6].id, m_nova.id, m_asr.id, "rater_alex", "human", "tie", "A", "tie", [], [], "Both intelligible; slight preference for A prosody."),
        (multi_samples[8].id, m_nova.id, m_poly.id, "rater_nina", "human", "A", "A", "A", [], [], "Very natural Persian cadence and clear vowels."),
        (multi_samples[8].id, m_nova.id, m_poly.id, "rater_alex", "human", "A", "A", "A", [], [], "Clean pronunciation across the Persian phrase."),
        (multi_samples[9].id, m_poly.id, m_edge.id, "rater_nina", "human", "A", "A", "A", [], ["robotic", "mispronunciation"], "EdgeTTS struggled on Persian numerals."),
        (multi_samples[9].id, m_poly.id, m_edge.id, "auto_judge_v1", "automated", "A", "A", "A", [], ["mispronunciation"], "Large WER gap favoring Model A."),
        (multi_samples[10].id, m_nova.id, m_asr.id, "rater_nina", "human", "A", "A", "tie", [], ["hesitation"], "Faster response cadence with no hesitation."),
        (multi_samples[10].id, m_nova.id, m_asr.id, "rater_alex", "human", "A", "tie", "A", [], [], "More accurate Persian phrasing on Model A."),
        (multi_samples[11].id, m_asr.id, m_edge.id, "rater_nina", "human", "A", "tie", "A", ["hesitation"], ["robotic"], "ASR output was more accurate despite minor pause."),
        (multi_samples[11].id, m_asr.id, m_edge.id, "auto_judge_v1", "automated", "A", "A", "A", [], ["robotic"], "Higher pronunciation score for Model A."),
    ]
    for s_id, ma, mb, rid, rtype, win, nat, intel, da, db_tags, rat in ab_specs:
        db.add(
            ABComparison(
                sample_id=s_id,
                model_a_id=ma,
                model_b_id=mb,
                rater_id=rid,
                rater_type=rtype,
                winner=win,
                naturalness_pref=nat,
                intelligibility_pref=intel,
                defect_tags_a=da,
                defect_tags_b=db_tags,
                rationale=rat,
            )
        )

    db.commit()
    return {
        "models": len(models),
        "datasets": 3,
        "samples": len(multi_samples) + len(fr_samples) + len(fa_samples),
        "runs": 6,
        "comparisons": len(ab_specs),
        "seeded": 1,
    }


if __name__ == "__main__":  # pragma: no cover
    with SessionLocal() as session:
        result = seed_database(session)
        print(f"Seed complete: {result}")
