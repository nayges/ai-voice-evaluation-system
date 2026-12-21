import pytest

from backend.app.services.evaluation_engine import (
    SignalMetrics,
    analyze_acoustic_defects,
    compute_cer,
    compute_cohens_kappa,
    compute_elo_leaderboard,
    compute_regression_diff,
    compute_wer,
    evaluate_sample,
    levenshtein_distance,
    normalize_text,
    percentile,
)


def test_normalize_text_multilingual():
    assert normalize_text("Hello, World!", "en") == "hello world"
    assert normalize_text("L’horaire d'hiver!", "fr-CA") == "l horaire d hiver"
    # Arabic Yeh/Kaf + ZWNJ normalization in Persian
    assert normalize_text("مي‌خواهم كتاب", "fa") == "می خواهم کتاب"


def test_levenshtein_edge_cases():
    assert levenshtein_distance([], []) == 0
    assert levenshtein_distance(["a", "b"], []) == 2
    assert levenshtein_distance([], ["x"]) == 1
    assert levenshtein_distance(["cat", "sat"], ["cat", "hat"]) == 1


def test_wer_and_cer_exact_and_errors():
    assert compute_wer("one two three four", "one two three four") == 0.0
    assert compute_wer("one two three four", "one two five four") == 0.25
    assert compute_wer("", "") == 0.0
    assert compute_wer("", "extra") == 1.0
    assert compute_cer("abcde", "abxde") == 0.2
    assert compute_cer("", "") == 0.0
    assert compute_cer("", "x") == 1.0
    # Persian WER should handle ZWNJ and Yeh/Kaf cleanly
    assert compute_wer("سلام کتاب شما", "سلام كتاب شما", "fa") == 0.0


def test_analyze_acoustic_defects_triggers_all_rules():
    bad_signal = SignalMetrics(
        peak_dbfs=-0.1,
        snr_db=12.0,
        clipping_ratio=0.02,
        pause_ratio=0.30,
        speaking_rate_wpm=215.0,
    )
    defects = analyze_acoustic_defects(bad_signal, wer=0.18, cer=0.10, ttfa_ms=700.0)
    assert set(defects) == {
        "clipping",
        "background_noise",
        "hesitation",
        "breathing",
        "mispronunciation",
        "robotic",
    }

    clean_signal = SignalMetrics(
        peak_dbfs=-3.5,
        snr_db=30.0,
        clipping_ratio=0.0,
        pause_ratio=0.12,
        speaking_rate_wpm=148.0,
    )
    assert analyze_acoustic_defects(clean_signal, wer=0.0, cer=0.0, ttfa_ms=200.0) == []


def test_evaluate_sample_bounds():
    clean = SignalMetrics(-3.2, 30.0, 0.0, 0.12, 148.0)
    ev = evaluate_sample("hello world today", "hello world today", "en", clean, 200.0)
    assert ev.wer == 0.0
    assert ev.cer == 0.0
    assert 4.0 <= ev.mos_score <= 5.0
    assert ev.pronunciation_score == 100.0
    assert ev.defect_tags == []


def test_percentile_calculations():
    assert percentile([], 50) == 0.0
    assert percentile([120.0], 95) == 120.0
    assert percentile([100.0, 200.0, 300.0, 400.0], 50) == 250.0
    assert percentile([100.0, 200.0, 300.0, 400.0], 0) == 100.0
    assert percentile([100.0, 200.0, 300.0, 400.0], 100) == 400.0


def test_elo_leaderboard_ordering():
    models = [
        {"id": 1, "name": "Alpha", "provider": "P1", "model_type": "tts"},
        {"id": 2, "name": "Beta", "provider": "P2", "model_type": "tts"},
        {"id": 3, "name": "Gamma", "provider": "P3", "model_type": "asr"},
    ]
    comparisons = [
        {"model_a_id": 1, "model_b_id": 2, "winner": "A"},
        {"model_a_id": 1, "model_b_id": 3, "winner": "A"},
        {"model_a_id": 2, "model_b_id": 3, "winner": "B"},
        {"model_a_id": 2, "model_b_id": 3, "winner": "tie"},
        {"model_a_id": 1, "model_b_id": 1, "winner": "A"},  # ignored self-match
        {"model_a_id": 99, "model_b_id": 2, "winner": "A"},  # ignored unknown
    ]
    board = compute_elo_leaderboard(models, comparisons)
    assert board[0]["model_name"] == "Alpha"
    assert board[0]["wins"] == 2
    assert board[0]["elo_rating"] > 1500.0
    assert board[-1]["model_name"] == "Beta"


def test_cohens_kappa_variants():
    # Insufficient data
    empty = compute_cohens_kappa([{"sample_id": 1, "model_a_id": 1, "model_b_id": 2, "winner": "A"}])
    assert empty["interpretation"] == "insufficient_data"
    assert empty["paired_items"] == 0

    # Perfect agreement including reversed pair order (B, A)
    perfect = compute_cohens_kappa(
        [
            {"sample_id": 1, "model_a_id": 1, "model_b_id": 2, "winner": "A"},
            {"sample_id": 1, "model_a_id": 2, "model_b_id": 1, "winner": "B"},
            {"sample_id": 2, "model_a_id": 1, "model_b_id": 2, "winner": "B"},
            {"sample_id": 2, "model_a_id": 1, "model_b_id": 2, "winner": "B"},
        ]
    )
    assert perfect["kappa"] == 1.0
    assert perfect["interpretation"] == "almost_perfect"

    # Degenerate constant labels (pe == 1.0, po == 1.0)
    const_agree = compute_cohens_kappa(
        [
            {"sample_id": 1, "model_a_id": 1, "model_b_id": 2, "winner": "A"},
            {"sample_id": 1, "model_a_id": 1, "model_b_id": 2, "winner": "A"},
        ]
    )
    assert const_agree["kappa"] == 1.0

    # Disagreement -> poor/slight
    disagree = compute_cohens_kappa(
        [
            {"sample_id": 1, "model_a_id": 1, "model_b_id": 2, "winner": "A"},
            {"sample_id": 1, "model_a_id": 1, "model_b_id": 2, "winner": "B"},
            {"sample_id": 2, "model_a_id": 1, "model_b_id": 2, "winner": "B"},
            {"sample_id": 2, "model_a_id": 1, "model_b_id": 2, "winner": "A"},
        ]
    )
    assert disagree["kappa"] < 0.0
    assert disagree["interpretation"] == "poor"


@pytest.mark.parametrize(
    ("cand_mos", "cand_wer", "expected"),
    [
        (4.6, 0.02, "improved"),
        (3.8, 0.10, "regressed"),
        (4.25, 0.045, "neutral"),
    ],
)
def test_regression_diff_verdicts(cand_mos, cand_wer, expected):
    base = {
        "id": 1,
        "name": "Base",
        "mean_wer": 0.04,
        "mean_cer": 0.02,
        "mean_mos": 4.2,
        "mean_prosody": 85.0,
        "mean_pronunciation": 92.0,
        "latency_p50_ms": 220.0,
        "latency_p95_ms": 300.0,
        "defect_rate": 0.1,
    }
    cand = {**base, "id": 2, "name": "Cand", "mean_mos": cand_mos, "mean_wer": cand_wer}
    diff = compute_regression_diff(base, cand, [])
    assert diff["verdict"] == expected
