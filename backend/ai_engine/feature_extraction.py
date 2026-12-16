"""Forensic acoustic feature extraction and perceptual audio fingerprinting."""

from typing import Dict, List, Tuple

import librosa
import numpy as np


FEATURE_NAMES = [
    "spectral_centroid_mean",
    "spectral_centroid_std",
    "spectral_bandwidth_mean",
    "spectral_bandwidth_std",
    "spectral_rolloff_mean",
    "spectral_rolloff_std",
    "spectral_flatness_mean",
    "spectral_flatness_std",
    "zcr_mean",
    "zcr_std",
    "high_freq_energy_ratio",
    "low_freq_energy_ratio",
    "pitch_median_hz",
    "pitch_jitter_std",
    "temporal_rms_delta_std",
    "mfcc_delta_var_mean",
]


def extract_forensic_features(samples: np.ndarray, sr: int = 16000) -> Tuple[np.ndarray, Dict[str, float]]:
    """Extract 16 acoustic/forensic features sensitive to neural vocoder & cloning artifacts."""
    n_fft = 1024
    hop = 256

    centroid = librosa.feature.spectral_centroid(y=samples, sr=sr, n_fft=n_fft, hop_length=hop)[0]
    bandwidth = librosa.feature.spectral_bandwidth(y=samples, sr=sr, n_fft=n_fft, hop_length=hop)[0]
    rolloff = librosa.feature.spectral_rolloff(y=samples, sr=sr, roll_percent=0.85, n_fft=n_fft, hop_length=hop)[0]
    flatness = librosa.feature.spectral_flatness(y=samples, n_fft=n_fft, hop_length=hop)[0]
    zcr = librosa.feature.zero_crossing_rate(y=samples, frame_length=n_fft, hop_length=hop)[0]

    # Power spectrum band ratios
    stft_pow = np.abs(librosa.stft(samples, n_fft=n_fft, hop_length=hop)) ** 2
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    total_energy = float(np.sum(stft_pow)) + 1e-12
    high_energy = float(np.sum(stft_pow[freqs >= 4000.0, :]))
    low_energy = float(np.sum(stft_pow[(freqs >= 80.0) & (freqs <= 350.0), :]))
    high_freq_ratio = high_energy / total_energy
    low_freq_ratio = low_energy / total_energy

    # Pitch contour & micro-jitter
    try:
        f0 = librosa.yin(samples, fmin=65.0, fmax=450.0, sr=sr, frame_length=1024, hop_length=hop)
        voiced = f0[(f0 > 70.0) & (f0 < 430.0)]
        if len(voiced) >= 4:
            pitch_median = float(np.median(voiced))
            pitch_jitter = float(np.std(np.diff(voiced)))
        else:
            pitch_median = 0.0
            pitch_jitter = 0.0
    except Exception:
        pitch_median = 0.0
        pitch_jitter = 0.0

    # Temporal RMS frame modulation
    rms = librosa.feature.rms(y=samples, frame_length=n_fft, hop_length=hop)[0]
    rms_delta_std = float(np.std(np.diff(rms))) if len(rms) > 2 else 0.0

    # MFCC temporal dynamics
    mfcc = librosa.feature.mfcc(y=samples, sr=sr, n_mfcc=20, n_fft=n_fft, hop_length=hop)
    if mfcc.shape[1] >= 9:
        delta_mfcc = librosa.feature.delta(mfcc)
        mfcc_delta_var = float(np.mean(np.var(delta_mfcc, axis=1)))
    else:
        mfcc_delta_var = float(np.mean(np.var(mfcc, axis=1)))

    values = np.array(
        [
            float(np.mean(centroid)),
            float(np.std(centroid)),
            float(np.mean(bandwidth)),
            float(np.std(bandwidth)),
            float(np.mean(rolloff)),
            float(np.std(rolloff)),
            float(np.mean(flatness)),
            float(np.std(flatness)),
            float(np.mean(zcr)),
            float(np.std(zcr)),
            high_freq_ratio,
            low_freq_ratio,
            pitch_median,
            pitch_jitter,
            rms_delta_std,
            mfcc_delta_var,
        ],
        dtype=np.float32,
    )
    values = np.nan_to_num(values, nan=0.0, posinf=0.0, neginf=0.0)
    metrics_dict = {name: round(float(val), 6) for name, val in zip(FEATURE_NAMES, values)}
    return values, metrics_dict


def compute_acoustic_fingerprint(samples: np.ndarray, sr: int = 16000) -> Tuple[str, List[float]]:
    """
    Compute a perceptual hash and L2-normalized 32-dim acoustic embedding for duplicate/re-encode matching.
    Note: This fingerprint represents acoustic similarity, NOT proof of speaker identity.
    """
    mfcc = librosa.feature.mfcc(y=samples, sr=sr, n_mfcc=20, n_fft=1024, hop_length=256)
    mfcc_mean = np.mean(mfcc, axis=1)

    mel = librosa.feature.melspectrogram(y=samples, sr=sr, n_fft=1024, hop_length=256, n_mels=12)
    mel_db_mean = np.mean(librosa.power_to_db(mel + 1e-9, ref=np.max), axis=1)

    embedding = np.concatenate([mfcc_mean, mel_db_mean]).astype(np.float32)
    norm = float(np.linalg.norm(embedding)) + 1e-8
    embedding_norm = embedding / norm

    # 64-bit spectral energy delta perceptual hash (16 hex chars)
    mel_65 = librosa.feature.melspectrogram(y=samples, sr=sr, n_fft=1024, hop_length=256, n_mels=65)
    band_means = np.mean(librosa.power_to_db(mel_65 + 1e-9, ref=np.max), axis=1)
    bits = (band_means[1:] > band_means[:-1]).astype(int)
    bit_str = "".join(str(b) for b in bits)
    p_hash = f"{int(bit_str, 2):016x}"

    return p_hash, [round(float(x), 6) for x in embedding_norm]


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom < 1e-8:
        return 0.0
    return float(np.clip(np.dot(a, b) / denom, -1.0, 1.0))
