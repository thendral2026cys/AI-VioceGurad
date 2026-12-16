"""Untrusted audio validation, safe decoding, and acoustic preprocessing."""

import hashlib
import io
from dataclasses import dataclass
from typing import Any, Dict, Tuple

import librosa
import numpy as np
import soundfile as sf


ALLOWED_CONTAINERS = {"WAV", "MP3", "FLAC", "OGG", "AIFF"}


@dataclass
class PreprocessedAudio:
    samples: np.ndarray
    sample_rate: int
    original_sample_rate: int
    original_channels: int
    duration_seconds: float
    detected_container: str
    mime_type: str
    codec_info: str
    file_size_bytes: int
    sha256_hash: str
    rms_energy: float
    snr_db: float
    preprocessing_summary: Dict[str, Any]


def _inspect_magic_bytes(raw_bytes: bytes) -> Tuple[str, str]:
    """Inspect leading bytes to verify actual audio container and block disguised executables."""
    if len(raw_bytes) < 16:
        raise ValueError("File is too small to be a valid audio recording.")

    head = raw_bytes[:16]

    # Explicitly reject common executable / document / web polyglots
    if head.startswith(b"MZ") or head.startswith(b"\x7fELF"):
        raise ValueError("Rejected: executable binary signature detected.")
    if head.startswith(b"%PDF") or head.startswith(b"PK\x03\x04"):
        raise ValueError("Rejected: non-audio archive or document signature detected.")
    lower_head = head.lstrip().lower()
    if lower_head.startswith(b"<html") or lower_head.startswith(b"<!doctype") or lower_head.startswith(b"<script"):
        raise ValueError("Rejected: script or markup payload detected.")

    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "WAV", "audio/wav"
    if head[:4] == b"fLaC":
        return "FLAC", "audio/flac"
    if head[:4] == b"OggS":
        return "OGG", "audio/ogg"
    if head[:4] == b"FORM" and head[8:12] in (b"AIFF", b"AIFC"):
        return "AIFF", "audio/aiff"
    if head[:3] == b"ID3":
        return "MP3", "audio/mpeg"

    # Scan first 4 KB for valid MPEG audio frame sync (0xFF followed by 0xE0 mask & non-reserved bitrate/layer)
    scan_limit = min(len(raw_bytes) - 2, 4096)
    for i in range(scan_limit):
        b0, b1 = raw_bytes[i], raw_bytes[i + 1]
        if b0 == 0xFF and (b1 & 0xE0) == 0xE0 and (b1 & 0x06) != 0x00:
            return "MP3", "audio/mpeg"

    raise ValueError("Unsupported or unrecognized audio file header. Allowed formats: WAV, MP3, FLAC, OGG, AIFF.")


def validate_audio_bytes(raw_bytes: bytes, max_bytes: int = 26_214_400) -> Dict[str, Any]:
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > max_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.")

    container, mime_type = _inspect_magic_bytes(raw_bytes)
    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    return {
        "detected_container": container,
        "mime_type": mime_type,
        "file_size_bytes": len(raw_bytes),
        "sha256_hash": sha256_hash,
    }


def _estimate_snr_db(samples: np.ndarray, frame_length: int = 1024, hop_length: int = 512) -> float:
    if len(samples) < frame_length:
        return 0.0
    frames = librosa.util.frame(samples, frame_length=frame_length, hop_length=hop_length)
    frame_energy = np.mean(frames ** 2, axis=0) + 1e-12
    noise_floor = float(np.percentile(frame_energy, 15))
    signal_peak = float(np.percentile(frame_energy, 90))
    snr = 10.0 * np.log10(max(signal_peak, 1e-12) / max(noise_floor, 1e-12))
    return float(np.clip(snr, -10.0, 80.0))


def decode_and_preprocess(
    raw_bytes: bytes,
    *,
    target_sr: int = 16000,
    min_seconds: float = 0.5,
    max_seconds: float = 180.0,
    max_bytes: int = 26_214_400,
) -> PreprocessedAudio:
    validation = validate_audio_bytes(raw_bytes, max_bytes=max_bytes)

    try:
        with sf.SoundFile(io.BytesIO(raw_bytes)) as snd:
            orig_sr = int(snd.samplerate)
            channels = int(snd.channels)
            fmt = str(snd.format)
            subtype = str(snd.subtype)
            if orig_sr <= 0 or channels <= 0:
                raise ValueError("Invalid audio stream parameters.")
            est_duration = len(snd) / float(orig_sr) if len(snd) > 0 else 0.0
            if est_duration > max_seconds * 1.5:
                raise ValueError(f"Audio duration exceeds maximum limit of {max_seconds:.0f} seconds.")
            audio_data = snd.read(dtype="float32", always_2d=True)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Failed to safely decode audio stream. File may be corrupted.") from exc

    if audio_data.size == 0:
        raise ValueError("Audio stream contains no samples.")

    # Convert to mono
    mono = np.mean(audio_data, axis=1).astype(np.float32)

    # Resample to uniform 16 kHz
    if orig_sr != target_sr:
        mono = librosa.resample(mono, orig_sr=orig_sr, target_sr=target_sr).astype(np.float32)

    raw_duration = len(mono) / float(target_sr)
    if raw_duration < min_seconds:
        raise ValueError(f"Audio is too short ({raw_duration:.2f}s). Minimum required is {min_seconds:.1f}s.")
    if raw_duration > max_seconds:
        mono = mono[: int(max_seconds * target_sr)]
        trimmed_note = f"Clamped to {max_seconds:.0f}s"
    else:
        trimmed_note = "Full clip retained"

    # Remove DC offset
    mono = mono - float(np.mean(mono))

    # Trim extreme silence at boundaries while preserving natural pauses
    trimmed, trim_idx = librosa.effects.trim(mono, top_db=40)
    if len(trimmed) >= int(min_seconds * target_sr):
        mono = trimmed

    duration_seconds = len(mono) / float(target_sr)
    if duration_seconds < min_seconds:
        raise ValueError("Recording contains insufficient active audio after silence trimming.")

    rms_energy = float(np.sqrt(np.mean(mono ** 2) + 1e-12))
    if rms_energy < 1e-5:
        raise ValueError("Recording is near-silent and cannot be reliably analyzed.")

    snr_db = _estimate_snr_db(mono)

    # Peak normalize to [-0.95, 0.95]
    peak = float(np.max(np.abs(mono)))
    if peak > 1e-6:
        mono = (mono / peak * 0.95).astype(np.float32)

    return PreprocessedAudio(
        samples=mono,
        sample_rate=target_sr,
        original_sample_rate=orig_sr,
        original_channels=channels,
        duration_seconds=round(duration_seconds, 3),
        detected_container=validation["detected_container"],
        mime_type=validation["mime_type"],
        codec_info=f"{fmt}/{subtype}",
        file_size_bytes=validation["file_size_bytes"],
        sha256_hash=validation["sha256_hash"],
        rms_energy=round(rms_energy, 6),
        snr_db=round(snr_db, 2),
        preprocessing_summary={
            "target_sample_rate": target_sr,
            "original_sample_rate": orig_sr,
            "channels_converted": f"{channels} -> 1 (mono)",
            "dc_offset_removed": True,
            "silence_trim_top_db": 40,
            "trim_bounds_samples": [int(trim_idx[0]), int(trim_idx[1])],
            "peak_normalized": 0.95,
            "clip_handling": trimmed_note,
        },
    )
