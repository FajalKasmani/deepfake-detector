"""
detector.py — Core Deepfake Audio Detection Engine
----------------------------------------------------
Uses Librosa for audio feature extraction and a rule-based
scoring system to classify audio as Real or Fake.

Features extracted:
  - MFCC (Mel-Frequency Cepstral Coefficients)
  - Pitch / F0 variation
  - Spectral Centroid
  - Spectral Rolloff
  - Zero Crossing Rate
  - RMS Energy
  - Chroma features
"""

import numpy as np
import librosa
import os
import subprocess
import tempfile
import shutil


# ─────────────────────────────────────────────
# Safe Audio Loader (handles WebM/Opus/M4A)
# ─────────────────────────────────────────────

def _find_ffmpeg() -> str | None:
    """Return path to ffmpeg executable, or None if not found."""
    try:
        import imageio_ffmpeg
        ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
        if ffmpeg_path and os.path.exists(ffmpeg_path):
            return ffmpeg_path
    except ImportError:
        pass

    # Common install locations
    candidates = [
        "ffmpeg",                                  # In PATH
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
        r"C:\ProgramData\chocolatey\bin\ffmpeg.exe",
    ]
    # Also search PATH entries
    path_dirs = os.environ.get("PATH", "").split(os.pathsep)
    for d in path_dirs:
        candidates.append(os.path.join(d, "ffmpeg.exe"))
        candidates.append(os.path.join(d, "ffmpeg"))

    for c in candidates:
        if shutil.which(c) or os.path.isfile(c):
            return c
    return None


def safe_load_audio(audio_path: str, sr: int = 22050, duration: float = 30.0):
    """
    Robustly load audio from any format.

    Strategy:
      1. Try librosa.load() directly (works for WAV, FLAC, MP3 with audioread).
      2. If that fails, convert to WAV via FFmpeg and retry.
      3. If FFmpeg not found, raise a user-friendly error.

    Returns:
        y  (np.ndarray): audio time series
        sr (int): sample rate
    """
    # ── Attempt 1: direct load ─────────────────────────────────────────
    try:
        y, sr_out = librosa.load(audio_path, sr=sr, mono=True, duration=duration)
        return y, sr_out
    except Exception as first_err:
        pass  # Try conversion next

    # ── Attempt 2: convert via FFmpeg ──────────────────────────────────
    ffmpeg = _find_ffmpeg()
    if ffmpeg:
        tmp_wav = tempfile.mktemp(suffix=".wav")
        try:
            cmd = [
                ffmpeg, "-y",
                "-i", audio_path,
                "-ar", str(sr),
                "-ac", "1",          # mono
                "-f", "wav",
                tmp_wav,
            ]
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30,
            )
            if result.returncode != 0:
                raise RuntimeError(
                    f"FFmpeg conversion failed:\n{result.stderr.decode(errors='ignore')}"
                )
            y, sr_out = librosa.load(tmp_wav, sr=sr, mono=True, duration=duration)
            return y, sr_out
        finally:
            if os.path.exists(tmp_wav):
                os.remove(tmp_wav)

    # ── No recovery possible ───────────────────────────────────────────
    ext = os.path.splitext(audio_path)[1].lower()
    raise ValueError(
        f"Cannot decode '{ext}' audio on this system. "
        "Please install FFmpeg (https://ffmpeg.org/download.html) "
        "or upload a .wav / .mp3 file instead."
    )


# ─────────────────────────────────────────────
# Feature Extraction
# ─────────────────────────────────────────────

def extract_features(audio_path: str) -> dict:
    """
    Load audio and extract a rich set of acoustic features.
    Returns a dict of named feature values.
    """
    # Load audio safely — handles WAV, MP3, WebM, OGG, FLAC, M4A
    y, sr = safe_load_audio(audio_path, sr=22050, duration=30.0)

    if len(y) < sr * 0.5:
        raise ValueError("Audio too short (< 0.5 seconds). Please upload a longer clip.")

    features = {}

    # ── MFCCs ──────────────────────────────────────────────────────────
    # 13 coefficients; captures timbral texture
    mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
    features["mfcc_mean"] = float(np.mean(mfccs))
    features["mfcc_std"]  = float(np.std(mfccs))
    features["mfcc_delta_mean"] = float(np.mean(np.diff(mfccs, axis=1)))

    # ── Spectral Centroid ───────────────────────────────────────────────
    # "Brightness" of the sound
    spectral_centroid = librosa.feature.spectral_centroid(y=y, sr=sr)
    features["spectral_centroid_mean"] = float(np.mean(spectral_centroid))
    features["spectral_centroid_std"]  = float(np.std(spectral_centroid))

    # ── Spectral Rolloff ────────────────────────────────────────────────
    spectral_rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr)
    features["spectral_rolloff_mean"] = float(np.mean(spectral_rolloff))

    # ── Spectral Bandwidth ──────────────────────────────────────────────
    spectral_bw = librosa.feature.spectral_bandwidth(y=y, sr=sr)
    features["spectral_bandwidth_mean"] = float(np.mean(spectral_bw))
    features["spectral_bandwidth_std"]  = float(np.std(spectral_bw))

    # ── Spectral Flatness ───────────────────────────────────────────────
    # Flat = noise-like; peaked = tonal (AI voices tend to be peakier)
    spectral_flatness = librosa.feature.spectral_flatness(y=y)
    features["spectral_flatness_mean"] = float(np.mean(spectral_flatness))

    # ── Zero Crossing Rate ──────────────────────────────────────────────
    zcr = librosa.feature.zero_crossing_rate(y)
    features["zcr_mean"] = float(np.mean(zcr))
    features["zcr_std"]  = float(np.std(zcr))

    # ── RMS Energy ─────────────────────────────────────────────────────
    rms = librosa.feature.rms(y=y)
    features["rms_mean"] = float(np.mean(rms))
    features["rms_std"]  = float(np.std(rms))

    # ── Pitch (F0) via PYIN ────────────────────────────────────────────
    # Pitch variation is a key marker for naturalness
    try:
        f0, voiced_flag, _ = librosa.pyin(
            y,
            fmin=librosa.note_to_hz("C2"),
            fmax=librosa.note_to_hz("C7"),
            sr=sr,
        )
        f0_clean = f0[voiced_flag & ~np.isnan(f0)]
        if len(f0_clean) > 0:
            features["pitch_mean"]        = float(np.mean(f0_clean))
            features["pitch_std"]         = float(np.std(f0_clean))
            features["pitch_range"]       = float(np.ptp(f0_clean))
            features["pitch_voiced_ratio"] = float(len(f0_clean) / len(f0))
        else:
            features["pitch_mean"]        = 0.0
            features["pitch_std"]         = 0.0
            features["pitch_range"]       = 0.0
            features["pitch_voiced_ratio"] = 0.0
    except Exception:
        features["pitch_mean"]        = 0.0
        features["pitch_std"]         = 0.0
        features["pitch_range"]       = 0.0
        features["pitch_voiced_ratio"] = 0.0

    # ── Chroma Features ────────────────────────────────────────────────
    chroma = librosa.feature.chroma_stft(y=y, sr=sr)
    features["chroma_mean"] = float(np.mean(chroma))
    features["chroma_std"]  = float(np.std(chroma))

    # ── Harmonic & Percussive Ratio ─────────────────────────────────────
    y_harmonic, y_percussive = librosa.effects.hpss(y)
    features["harmonic_ratio"] = float(
        np.mean(np.abs(y_harmonic)) / (np.mean(np.abs(y_percussive)) + 1e-9)
    )

    return features


# ─────────────────────────────────────────────
# Rule-Based Scoring Engine
# ─────────────────────────────────────────────

def score_features(features: dict) -> tuple[float, dict]:
    """
    Apply heuristic rules and return a fake_score in [0, 1].
    Higher score → more likely to be AI-generated / Deepfake.

    Returns:
        fake_score (float): 0 = definitely real, 1 = definitely fake
        rule_scores (dict): per-rule contribution for explainability
    """
    rule_scores = {}

    # ── Rule 1: Pitch Variation ─────────────────────────────────────────
    # Modern AI voices can be highly expressive and sometimes over-exaggerated
    pitch_std = features.get("pitch_std", 0)
    if pitch_std < 10:       # Almost no variation
        rule_scores["pitch_variation"] = 0.20
    elif pitch_std < 30:     # Low variation
        rule_scores["pitch_variation"] = 0.45
    elif pitch_std < 65:     # Moderate
        rule_scores["pitch_variation"] = 0.70
    else:                    # High variation (Over-expressive AI)
        rule_scores["pitch_variation"] = 0.95

    # ── Rule 2: MFCC Consistency ───────────────────────────────────────
    # Modern AI models might introduce synthetic variations
    mfcc_std = features.get("mfcc_std", 0)
    if mfcc_std < 25:
        rule_scores["mfcc_consistency"] = 0.15
    elif mfcc_std < 60:
        rule_scores["mfcc_consistency"] = 0.40
    elif mfcc_std < 95:
        rule_scores["mfcc_consistency"] = 0.65
    else:
        rule_scores["mfcc_consistency"] = 0.90

    # ── Rule 3: Spectral Flatness ──────────────────────────────────────
    sf = features.get("spectral_flatness_mean", 0)
    if sf < 0.005:
        rule_scores["spectral_flatness"] = 0.15
    elif sf < 0.02:
        rule_scores["spectral_flatness"] = 0.50
    elif sf < 0.05:
        rule_scores["spectral_flatness"] = 0.80
    else:
        rule_scores["spectral_flatness"] = 0.95

    # ── Rule 4: ZCR Stability ──────────────────────────────────────────
    zcr_std = features.get("zcr_std", 0)
    if zcr_std < 0.015:
        rule_scores["zcr_stability"] = 0.10
    elif zcr_std < 0.04:
        rule_scores["zcr_stability"] = 0.30
    elif zcr_std < 0.07:
        rule_scores["zcr_stability"] = 0.55
    else:
        rule_scores["zcr_stability"] = 0.85

    # ── Rule 5: Harmonic Ratio ─────────────────────────────────────────
    # Real audio in good mics is clean (high harmonic ratio).
    # Modern deepfakes might have synthetic artifacts/noise (low harmonic ratio).
    hr = features.get("harmonic_ratio", 1)
    if hr > 1.8:
        rule_scores["harmonic_ratio"] = 0.15
    elif hr > 1.2:
        rule_scores["harmonic_ratio"] = 0.40
    elif hr > 0.8:
        rule_scores["harmonic_ratio"] = 0.70
    else:
        rule_scores["harmonic_ratio"] = 0.95

    # ── Rule 6: Spectral Centroid Stability ────────────────────────────
    sc_std = features.get("spectral_centroid_std", 0)
    if sc_std < 300:
        rule_scores["spectral_stability"] = 0.20
    elif sc_std < 700:
        rule_scores["spectral_stability"] = 0.55
    else:
        rule_scores["spectral_stability"] = 0.80

    # ── Rule 7: Voiced Ratio ───────────────────────────────────────────
    vr = features.get("pitch_voiced_ratio", 0.5)
    if vr > 0.85:
        rule_scores["voiced_ratio"] = 0.15
    elif vr > 0.65:
        rule_scores["voiced_ratio"] = 0.45
    else:
        rule_scores["voiced_ratio"] = 0.80

    # Weighted average (Shifted heavily towards catching modern AI artifacts)
    weights = {
        "pitch_variation":    0.10,
        "mfcc_consistency":   0.10,
        "spectral_flatness":  0.35,  
        "zcr_stability":      0.05,
        "harmonic_ratio":     0.30,  
        "spectral_stability": 0.05,
        "voiced_ratio":       0.05,
    }

    fake_score = sum(rule_scores[k] * weights[k] for k in weights)

    return fake_score, rule_scores


# ─────────────────────────────────────────────
# Main Detection Pipeline
# ─────────────────────────────────────────────

def detect(audio_path: str) -> dict:
    """
    Full pipeline: extract features → score → build result dict.
    """
    features    = extract_features(audio_path)
    fake_score, rule_scores = score_features(features)

    # Clamp to [0, 1]
    fake_score = max(0.0, min(1.0, fake_score))

    # ── Label ──────────────────────────────────────────────────────────
    if fake_score >= 0.55:
        result     = "Fake"
        confidence = round(fake_score * 100, 1)
    else:
        result     = "Real"
        confidence = round((1 - fake_score) * 100, 1)

    # ── Risk Level ─────────────────────────────────────────────────────
    if fake_score >= 0.70:
        risk = "High"
    elif fake_score >= 0.45:
        risk = "Medium"
    else:
        risk = "Low"

    return {
        "result":     result,
        "confidence": confidence,
        "risk":       risk,
        "fake_score": round(fake_score, 4),
        "details": {
            "pitch_mean":          round(features.get("pitch_mean", 0), 2),
            "pitch_std":           round(features.get("pitch_std", 0), 2),
            "pitch_range":         round(features.get("pitch_range", 0), 2),
            "mfcc_mean":           round(features.get("mfcc_mean", 0), 2),
            "mfcc_std":            round(features.get("mfcc_std", 0), 2),
            "spectral_centroid":   round(features.get("spectral_centroid_mean", 0), 2),
            "spectral_flatness":   round(features.get("spectral_flatness_mean", 0), 5),
            "zcr_mean":            round(features.get("zcr_mean", 0), 4),
            "harmonic_ratio":      round(features.get("harmonic_ratio", 0), 3),
            "voiced_ratio":        round(features.get("pitch_voiced_ratio", 0), 3),
        },
        "rule_scores": {k: round(v, 3) for k, v in rule_scores.items()},
    }
