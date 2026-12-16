"""Spectrogram tensor generation and real audio visualization builders."""

from typing import Any, Dict, List

import librosa
import numpy as np


MODEL_N_MELS = 64
MODEL_TIME_FRAMES = 128
MODEL_N_FFT = 1024
MODEL_HOP_LENGTH = 256


def compute_model_log_mel(samples: np.ndarray, sr: int = 16000) -> np.ndarray:
    """Return a standardized (64, 128) float32 Log-Mel Spectrogram for VoiceGuardCNN."""
    target_samples = (MODEL_TIME_FRAMES - 1) * MODEL_HOP_LENGTH + MODEL_N_FFT
    y = samples.astype(np.float32)

    if len(y) < target_samples:
        # Tile shorter audio smoothly rather than zero-padding dead silence
        repeats = int(np.ceil(target_samples / max(len(y), 1)))
        y = np.tile(y, repeats)[:target_samples]
    elif len(y) > target_samples:
        # Center segment preserves primary spoken content
        start = (len(y) - target_samples) // 2
        y = y[start : start + target_samples]

    mel = librosa.feature.melspectrogram(
        y=y,
        sr=sr,
        n_fft=MODEL_N_FFT,
        hop_length=MODEL_HOP_LENGTH,
        n_mels=MODEL_N_MELS,
        fmin=20.0,
        fmax=sr / 2.0,
    )
    log_mel = librosa.power_to_db(mel, ref=np.max)
    # Normalize per-clip to zero mean, unit std for speaker loudness invariance
    mean = float(np.mean(log_mel))
    std = float(np.std(log_mel)) + 1e-6
    norm_mel = ((log_mel - mean) / std).astype(np.float32)

    if norm_mel.shape[1] < MODEL_TIME_FRAMES:
        pad = MODEL_TIME_FRAMES - norm_mel.shape[1]
        norm_mel = np.pad(norm_mel, ((0, 0), (0, pad)), mode="edge")
    return norm_mel[:, :MODEL_TIME_FRAMES]


def build_audio_visualizations(samples: np.ndarray, sr: int = 16000) -> Dict[str, Any]:
    """Build real waveform, spectrogram, frequency spectrum, and MFCC data from uploaded audio."""
    duration = len(samples) / float(sr)

    # 1. Waveform envelope (200 buckets with min/max/rms)
    num_buckets = 200
    bucket_size = max(1, len(samples) // num_buckets)
    waveform: List[Dict[str, float]] = []
    for i in range(0, len(samples), bucket_size):
        chunk = samples[i : i + bucket_size]
        if len(chunk) == 0:
            continue
        t = round(i / float(sr), 3)
        waveform.append(
            {
                "t": t,
                "min": round(float(np.min(chunk)), 4),
                "max": round(float(np.max(chunk)), 4),
                "rms": round(float(np.sqrt(np.mean(chunk ** 2))), 4),
            }
        )
        if len(waveform) >= num_buckets:
            break

    # 2. Spectrogram matrix (40 Mel bins x up to 72 time frames)
    mel = librosa.feature.melspectrogram(y=samples, sr=sr, n_fft=1024, hop_length=256, n_mels=40, fmin=20.0, fmax=sr / 2.0)
    mel_db = librosa.power_to_db(mel, ref=np.max)
    step_t = max(1, mel_db.shape[1] // 72)
    mel_ds = mel_db[:, ::step_t][:, :72]
    times = [round(float(idx * step_t * 256 / sr), 2) for idx in range(mel_ds.shape[1])]
    mel_freqs = librosa.mel_frequencies(n_mels=40, fmin=20.0, fmax=sr / 2.0)

    spectrogram_payload = {
        "times": times,
        "freqs_hz": [round(float(f), 1) for f in mel_freqs],
        "matrix_db": [[round(float(v), 2) for v in row] for row in mel_ds],
        "min_db": round(float(np.min(mel_ds)), 2),
        "max_db": round(float(np.max(mel_ds)), 2),
    }

    # 3. Averaged FFT Frequency Spectrum (64 bins from 0 to 8000 Hz)
    stft = np.abs(librosa.stft(samples, n_fft=1024, hop_length=512))
    avg_mag = np.mean(stft, axis=1) + 1e-9
    avg_db = librosa.amplitude_to_db(avg_mag, ref=np.max)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=1024)
    bin_step = max(1, len(freqs) // 64)
    freq_spectrum = {
        "freqs_hz": [round(float(freqs[i]), 1) for i in range(0, len(freqs), bin_step)][:64],
        "magnitude_db": [round(float(np.mean(avg_db[i : i + bin_step])), 2) for i in range(0, len(avg_db), bin_step)][:64],
    }

    # 4. MFCC Heatmap (20 coeffs x up to 64 frames)
    mfcc = librosa.feature.mfcc(y=samples, sr=sr, n_mfcc=20, n_fft=1024, hop_length=256)
    mfcc_step = max(1, mfcc.shape[1] // 64)
    mfcc_ds = mfcc[:, ::mfcc_step][:, :64]
    mfcc_times = [round(float(idx * mfcc_step * 256 / sr), 2) for idx in range(mfcc_ds.shape[1])]

    mfcc_payload = {
        "coeffs": [f"MFCC-{i + 1}" for i in range(mfcc_ds.shape[0])],
        "times": mfcc_times,
        "matrix": [[round(float(v), 2) for v in row] for row in mfcc_ds],
        "duration_seconds": round(duration, 3),
    }

    return {
        "waveform": waveform,
        "spectrogram": spectrogram_payload,
        "frequency_spectrum": freq_spectrum,
        "mfcc": mfcc_payload,
    }
