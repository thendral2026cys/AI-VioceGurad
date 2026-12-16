"""Phase 2 tests: audio validation, magic-byte blocking, decoding, feature extraction, real PyTorch inference, & fingerprinting."""

import io
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from ai_engine.feature_extraction import cosine_similarity
from ai_engine.inference import InferenceEngine
from ai_engine.preprocessing import decode_and_preprocess, validate_audio_bytes
from ai_engine.train_baseline import _synthesize_natural_vocal_clip, _synthesize_vocoder_clone_clip


def _to_wav_bytes(samples: np.ndarray, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, samples, sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def _to_ogg_bytes(samples: np.ndarray, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, samples, sr, format="OGG", subtype="VORBIS")
    return buf.getvalue()


def test_malicious_and_invalid_uploads_rejected():
    with pytest.raises(ValueError, match="executable"):
        validate_audio_bytes(b"MZ" + b"\x00" * 64)

    with pytest.raises(ValueError, match="non-audio"):
        validate_audio_bytes(b"%PDF-1.7\n" + b"0" * 64)

    with pytest.raises(ValueError, match="script or markup"):
        validate_audio_bytes(b"<script>alert(1)</script>" + b" " * 32)

    with pytest.raises(ValueError, match="maximum allowed size"):
        validate_audio_bytes(b"RIFF" + b"\x00" * 100, max_bytes=50)


def test_short_or_silent_audio_rejected():
    sr = 16000
    too_short = _to_wav_bytes(np.zeros(int(0.2 * sr), dtype=np.float32), sr)
    with pytest.raises(ValueError, match="too short"):
        decode_and_preprocess(too_short, min_seconds=0.5)

    silent = _to_wav_bytes(np.zeros(int(2.0 * sr), dtype=np.float32), sr)
    with pytest.raises(ValueError, match="insufficient active audio|near-silent"):
        decode_and_preprocess(silent)


def test_real_inference_and_reencode_fingerprint():
    model_path = Path(__file__).resolve().parents[2] / "models" / "voiceguard_cnn_v1.0.0-baseline.pt"
    assert model_path.exists(), "Baseline checkpoint must exist before running Phase 2 tests."

    engine = InferenceEngine()
    rng = np.random.default_rng(999)

    gen_clip = _synthesize_natural_vocal_clip(rng, speaker_f0=145.0, duration=3.0)
    syn_clip = _synthesize_vocoder_clone_clip(rng, speaker_f0=145.0, variant=1, duration=3.0)

    gen_wav = _to_wav_bytes(gen_clip)
    gen_ogg = _to_ogg_bytes(gen_clip)
    syn_wav = _to_wav_bytes(syn_clip)

    out_gen = engine.analyze(gen_wav, weights_path=model_path, model_version="v1.0.0-baseline")
    out_gen_ogg = engine.analyze(gen_ogg, weights_path=model_path, model_version="v1.0.0-baseline")
    out_syn = engine.analyze(syn_wav, weights_path=model_path, model_version="v1.0.0-baseline")

    assert out_gen.classification in {"GENUINE", "POTENTIALLY_AI_GENERATED", "INCONCLUSIVE"}
    assert out_syn.classification in {"GENUINE", "POTENTIALLY_AI_GENERATED", "INCONCLUSIVE"}
    assert 0.0 <= out_gen.confidence_score <= 1.0
    assert 0.0 <= out_syn.raw_ai_probability <= 1.0
    assert out_syn.raw_ai_probability > out_gen.raw_ai_probability

    # Verify visualizations came from actual audio
    assert len(out_gen.visualizations["waveform"]) > 10
    assert len(out_gen.visualizations["spectrogram"]["matrix_db"]) == 40
    assert len(out_gen.visualizations["mfcc"]["matrix"]) == 20
    assert len(out_gen.visualizations["frequency_spectrum"]["freqs_hz"]) > 10

    # SHA-256 differs between WAV and OGG re-encode, but acoustic embedding similarity stays high
    assert out_gen.preprocessed.sha256_hash != out_gen_ogg.preprocessed.sha256_hash
    sim = cosine_similarity(out_gen.embedding_vector, out_gen_ogg.embedding_vector)
    assert sim > 0.90
