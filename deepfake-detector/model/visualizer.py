"""
visualizer.py — Audio Visualization Generator
-----------------------------------------------
Generates waveform and spectrogram images from audio files
using matplotlib and librosa. Images are saved to /static/.
"""

import os
import numpy as np
import librosa
import librosa.display
import matplotlib
matplotlib.use("Agg")   # Non-interactive backend (no GUI needed)
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec


STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "static")


def generate_visuals(audio_path: str, file_id: str) -> dict:
    """
    Generate waveform + spectrogram plots for the given audio file.

    Returns:
        dict with keys: 'waveform_path', 'spectrogram_path'
        Values are relative paths (relative to /static).
    """
    os.makedirs(STATIC_DIR, exist_ok=True)

    from model.detector import safe_load_audio
    y, sr = safe_load_audio(audio_path, sr=22050, duration=30.0)

    # ── Waveform ──────────────────────────────────────────────────────
    waveform_filename  = f"waveform_{file_id}.png"
    waveform_path_full = os.path.join(STATIC_DIR, waveform_filename)

    fig, ax = plt.subplots(figsize=(10, 2.5), facecolor="#0f0f1a")
    ax.set_facecolor("#0f0f1a")
    times = np.linspace(0, len(y) / sr, num=len(y))
    ax.plot(times, y, color="#6c63ff", linewidth=0.7, alpha=0.9)
    ax.fill_between(times, y, alpha=0.25, color="#6c63ff")
    ax.set_xlabel("Time (s)", color="#9ca3af", fontsize=9)
    ax.set_ylabel("Amplitude", color="#9ca3af", fontsize=9)
    ax.tick_params(colors="#6b7280", labelsize=8)
    for spine in ax.spines.values():
        spine.set_edgecolor("#1f2937")
    ax.set_title("Waveform", color="#e5e7eb", fontsize=11, pad=8)
    fig.tight_layout(pad=1.0)
    fig.savefig(waveform_path_full, dpi=140, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)

    # ── Mel Spectrogram ────────────────────────────────────────────────
    spec_filename  = f"spectrogram_{file_id}.png"
    spec_path_full = os.path.join(STATIC_DIR, spec_filename)

    S = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=128, fmax=8000)
    S_dB = librosa.power_to_db(S, ref=np.max)

    fig, ax = plt.subplots(figsize=(10, 3.0), facecolor="#0f0f1a")
    ax.set_facecolor("#0f0f1a")
    img = librosa.display.specshow(
        S_dB, x_axis="time", y_axis="mel", sr=sr,
        fmax=8000, ax=ax, cmap="magma"
    )
    cbar = fig.colorbar(img, ax=ax, format="%+2.0f dB")
    cbar.ax.yaxis.set_tick_params(color="#9ca3af")
    plt.setp(cbar.ax.yaxis.get_ticklabels(), color="#9ca3af", fontsize=8)
    ax.set_xlabel("Time (s)", color="#9ca3af", fontsize=9)
    ax.set_ylabel("Frequency (Hz)", color="#9ca3af", fontsize=9)
    ax.tick_params(colors="#6b7280", labelsize=8)
    for spine in ax.spines.values():
        spine.set_edgecolor("#1f2937")
    ax.set_title("Mel Spectrogram", color="#e5e7eb", fontsize=11, pad=8)
    fig.tight_layout(pad=1.0)
    fig.savefig(spec_path_full, dpi=140, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)

    return {
        "waveform_path":     f"/static/{waveform_filename}",
        "spectrogram_path":  f"/static/{spec_filename}",
    }
