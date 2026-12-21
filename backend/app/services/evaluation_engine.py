"""Deterministic multilingual voice & speech evaluation engine.

Implements:
- Unicode/script-aware text normalization (EN, FR-CA, FA)
- Exact Levenshtein Word Error Rate (WER) and Character Error Rate (CER)
- Acoustic & prosody defect tagging rules
- Composite MOS, prosody, and pronunciation scoring
- Linear-interpolated latency percentiles (p50/p95)
- Elo & win-rate leaderboard from blind A/B comparisons
- Cohen's kappa inter-annotator agreement on paired items
- Run-to-run regression diffing
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import math
import re
import unicodedata
from typing import Iterable, Sequence

VALID_DEFECT_TAGS = (
    "clipping",
    "robotic",
    "breathing",
    "hesitation",
    "mispronunciation",
    "background_noise",
)

_PUNCT_RE = re.compile(r"[^\w\s\u0600-\u06FF]", re.UNICODE)
_MULTI_SPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class SignalMetrics:
    peak_dbfs: float
    snr_db: float
    clipping_ratio: float
    pause_ratio: float
    speaking_rate_wpm: float


@dataclass(frozen=True)
class SampleEvaluation:
    wer: float
    cer: float
    mos_score: float
    prosody_score: float
    pronunciation_score: float
    defect_tags: list[str]


def normalize_text(text: str, language: str = "en") -> str:
    """Normalize transcript text for fair WER/CER scoring across EN, FR-CA, and FA."""
    cleaned = unicodedata.normalize("NFC", text or "")
    if language.lower().startswith("fa"):
        # Unify Arabic vs Persian Yeh/Kaf and treat ZWNJ as space for word boundary consistency
        cleaned = (
            cleaned.replace("ي", "ی")
            .replace("ك", "ک")
            .replace("‌", " ")
            .replace("ـ", "")
        )
    elif language.lower().startswith("fr"):
        cleaned = cleaned.replace("’", "'").replace("'", " ")
    cleaned = cleaned.lower()
    cleaned = _PUNCT_RE.sub(" ", cleaned)
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def levenshtein_distance(seq1: Sequence[str], seq2: Sequence[str]) -> int:
    """Compute exact Levenshtein edit distance between two token sequences."""
    n, m = len(seq1), len(seq2)
    if n == 0:
        return m
    if m == 0:
        return n
    prev = list(range(m + 1))
    curr = [0] * (m + 1)
    for i in range(1, n + 1):
        curr[0] = i
        a = seq1[i - 1]
        for j in range(1, m + 1):
            cost = 0 if a == seq2[j - 1] else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev, curr = curr, prev
    return prev[m]


def compute_wer(reference: str, hypothesis: str, language: str = "en") -> float:
    """Compute Word Error Rate in [0.0, 1.0+] rounded to 4 decimals."""
    ref_words = normalize_text(reference, language).split()
    hyp_words = normalize_text(hypothesis, language).split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    dist = levenshtein_distance(ref_words, hyp_words)
    return round(dist / len(ref_words), 4)


def compute_cer(reference: str, hypothesis: str, language: str = "en") -> float:
    """Compute Character Error Rate (ignoring spaces) rounded to 4 decimals."""
    ref_chars = list(normalize_text(reference, language).replace(" ", ""))
    hyp_chars = list(normalize_text(hypothesis, language).replace(" ", ""))
    if not ref_chars:
        return 0.0 if not hyp_chars else 1.0
    dist = levenshtein_distance(ref_chars, hyp_chars)
    return round(dist / len(ref_chars), 4)


def analyze_acoustic_defects(
    signal: SignalMetrics,
    wer: float,
    cer: float,
    ttfa_ms: float,
) -> list[str]:
    """Deterministically tag audio/speech defects from signal metrics, errors, and latency."""
    defects: list[str] = []
    if signal.clipping_ratio >= 0.015 or signal.peak_dbfs >= -0.3:
        defects.append("clipping")
    if signal.snr_db < 15.0:
        defects.append("background_noise")
    if signal.pause_ratio >= 0.28 or ttfa_ms >= 650.0:
        defects.append("hesitation")
    if signal.pause_ratio >= 0.20 and signal.snr_db < 22.0:
        defects.append("breathing")
    if wer >= 0.12 or cer >= 0.08:
        defects.append("mispronunciation")
    if (
        signal.speaking_rate_wpm < 105.0
        or signal.speaking_rate_wpm > 205.0
        or (cer >= 0.05 and signal.pause_ratio < 0.06)
    ):
        defects.append("robotic")
    return defects


def evaluate_sample(
    reference: str,
    hypothesis: str,
    language: str,
    signal: SignalMetrics,
    ttfa_ms: float,
) -> SampleEvaluation:
    """Compute WER, CER, defect tags, and composite MOS/prosody/pronunciation scores."""
    wer = compute_wer(reference, hypothesis, language)
    cer = compute_cer(reference, hypothesis, language)
    defects = analyze_acoustic_defects(signal, wer, cer, ttfa_ms)

    # Pronunciation score (0-100): driven by WER and CER accuracy
    pronunciation = max(0.0, min(100.0, 100.0 - (wer * 58.0 + cer * 42.0)))

    # Prosody score (0-100): ideal speaking rate ~148 wpm, ideal pause ratio ~0.12, clean SNR
    rate_penalty = abs(signal.speaking_rate_wpm - 148.0) * 0.28
    pause_penalty = abs(signal.pause_ratio - 0.12) * 85.0
    snr_bonus = max(-14.0, min(6.0, (signal.snr_db - 20.0) * 0.55))
    latency_penalty = max(0.0, (ttfa_ms - 350.0) * 0.025)
    prosody = max(0.0, min(100.0, 92.0 - rate_penalty - pause_penalty + snr_bonus - latency_penalty))

    # Composite MOS (1.0-5.0): weighted blend minus defect penalties
    base_mos = 1.0 + 4.0 * (0.50 * (pronunciation / 100.0) + 0.50 * (prosody / 100.0))
    defect_penalty = 0.16 * len(defects)
    mos = max(1.0, min(5.0, base_mos - defect_penalty))

    return SampleEvaluation(
        wer=round(wer, 4),
        cer=round(cer, 4),
        mos_score=round(mos, 2),
        prosody_score=round(prosody, 1),
        pronunciation_score=round(pronunciation, 1),
        defect_tags=defects,
    )


def percentile(values: Sequence[float], pct: float) -> float:
    """Compute linear-interpolated percentile (0-100)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(float(ordered[0]), 2)
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return round(float(ordered[lo]), 2)
    weight = rank - lo
    return round(float(ordered[lo] * (1.0 - weight) + ordered[hi] * weight), 2)


def compute_elo_leaderboard(
    models: Iterable[dict],
    comparisons: Iterable[dict],
    k_factor: float = 24.0,
    initial_rating: float = 1500.0,
) -> list[dict]:
    """Compute Elo ratings and win/loss/tie statistics from A/B comparisons."""
    ratings: dict[int, float] = {}
    stats: dict[int, dict] = {}
    for m in models:
        mid = int(m["id"])
        ratings[mid] = initial_rating
        stats[mid] = {
            "model_id": mid,
            "model_name": m["name"],
            "provider": m["provider"],
            "model_type": m["model_type"],
            "wins": 0,
            "losses": 0,
            "ties": 0,
            "matches": 0,
        }

    for cmp in comparisons:
        a = int(cmp["model_a_id"])
        b = int(cmp["model_b_id"])
        if a not in ratings or b not in ratings or a == b:
            continue
        winner = str(cmp["winner"]).upper()
        if winner == "A":
            sa, sb = 1.0, 0.0
            stats[a]["wins"] += 1
            stats[b]["losses"] += 1
        elif winner == "B":
            sa, sb = 0.0, 1.0
            stats[b]["wins"] += 1
            stats[a]["losses"] += 1
        else:
            sa, sb = 0.5, 0.5
            stats[a]["ties"] += 1
            stats[b]["ties"] += 1

        stats[a]["matches"] += 1
        stats[b]["matches"] += 1

        ea = 1.0 / (1.0 + 10.0 ** ((ratings[b] - ratings[a]) / 400.0))
        eb = 1.0 - ea
        ratings[a] += k_factor * (sa - ea)
        ratings[b] += k_factor * (sb - eb)

    leaderboard = []
    for mid, row in stats.items():
        matches = row["matches"]
        win_rate = round((row["wins"] + 0.5 * row["ties"]) / matches, 4) if matches else 0.0
        leaderboard.append(
            {
                **row,
                "elo_rating": round(ratings[mid], 1),
                "win_rate": win_rate,
            }
        )
    leaderboard.sort(key=lambda r: (r["elo_rating"], r["win_rate"]), reverse=True)
    return leaderboard


def _kappa_label(kappa: float) -> str:
    if kappa >= 0.81:
        return "almost_perfect"
    if kappa >= 0.61:
        return "substantial"
    if kappa >= 0.41:
        return "moderate"
    if kappa >= 0.21:
        return "fair"
    if kappa >= 0.0:
        return "slight"
    return "poor"


def compute_cohens_kappa(comparisons: Iterable[dict]) -> dict:
    """Compute Cohen's kappa across paired judgments on identical (sample, model_a, model_b) items."""
    grouped: dict[tuple[int, int, int], list[str]] = defaultdict(list)
    for cmp in comparisons:
        a = int(cmp["model_a_id"])
        b = int(cmp["model_b_id"])
        winner = str(cmp["winner"]).upper()
        # Canonicalize ordering so (A,B) and (B,A) on the same sample pair properly
        if a < b:
            key = (int(cmp["sample_id"]), a, b)
            norm_winner = winner
        else:
            key = (int(cmp["sample_id"]), b, a)
            norm_winner = "B" if winner == "A" else ("A" if winner == "B" else "TIE")
        grouped[key].append(norm_winner)

    pairs: list[tuple[str, str]] = []
    for votes in grouped.values():
        if len(votes) >= 2:
            # Take all distinct unordered pairs of ratings on the same item
            for i in range(len(votes)):
                for j in range(i + 1, len(votes)):
                    pairs.append((votes[i], votes[j]))

    if not pairs:
        return {
            "kappa": 0.0,
            "observed_agreement": 0.0,
            "expected_agreement": 0.0,
            "paired_items": 0,
            "interpretation": "insufficient_data",
        }

    total = len(pairs)
    agreements = sum(1 for r1, r2 in pairs if r1 == r2)
    po = agreements / total

    labels = ("A", "B", "TIE")
    pe = 0.0
    for lbl in labels:
        p1 = sum(1 for r1, _ in pairs if r1 == lbl) / total
        p2 = sum(1 for _, r2 in pairs if r2 == lbl) / total
        pe += p1 * p2

    if math.isclose(1.0 - pe, 0.0):
        kappa = 1.0 if math.isclose(po, 1.0) else 0.0
    else:
        kappa = (po - pe) / (1.0 - pe)

    return {
        "kappa": round(kappa, 4),
        "observed_agreement": round(po, 4),
        "expected_agreement": round(pe, 4),
        "paired_items": total,
        "interpretation": _kappa_label(kappa),
    }


def compute_regression_diff(baseline: dict, candidate: dict, per_sample_pairs: list[dict]) -> dict:
    """Compute metric deltas and regression verdict between baseline and candidate runs."""
    wer_delta = round(candidate["mean_wer"] - baseline["mean_wer"], 4)
    cer_delta = round(candidate["mean_cer"] - baseline["mean_cer"], 4)
    mos_delta = round(candidate["mean_mos"] - baseline["mean_mos"], 2)
    prosody_delta = round(candidate["mean_prosody"] - baseline["mean_prosody"], 1)
    pronunciation_delta = round(candidate["mean_pronunciation"] - baseline["mean_pronunciation"], 1)
    p50_delta = round(candidate["latency_p50_ms"] - baseline["latency_p50_ms"], 1)
    p95_delta = round(candidate["latency_p95_ms"] - baseline["latency_p95_ms"], 1)
    defect_delta = round(candidate["defect_rate"] - baseline["defect_rate"], 4)

    # Verdict heuristic: MOS drop >= 0.15 or WER increase >= 0.025 -> regressed; MOS gain >= 0.15 or WER drop >= 0.025 -> improved
    if mos_delta <= -0.15 or wer_delta >= 0.025:
        verdict = "regressed"
    elif mos_delta >= 0.15 or wer_delta <= -0.025:
        verdict = "improved"
    else:
        verdict = "neutral"

    return {
        "baseline_run_id": baseline["id"],
        "baseline_run_name": baseline["name"],
        "candidate_run_id": candidate["id"],
        "candidate_run_name": candidate["name"],
        "verdict": verdict,
        "deltas": {
            "mean_wer": wer_delta,
            "mean_cer": cer_delta,
            "mean_mos": mos_delta,
            "mean_prosody": prosody_delta,
            "mean_pronunciation": pronunciation_delta,
            "latency_p50_ms": p50_delta,
            "latency_p95_ms": p95_delta,
            "defect_rate": defect_delta,
        },
        "per_sample": per_sample_pairs,
    }
