"""End-to-end local AI voice detection inference pipeline."""

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch

from ai_engine.feature_extraction import compute_acoustic_fingerprint, extract_forensic_features
from ai_engine.model import VoiceGuardCNN, load_checkpoint
from ai_engine.preprocessing import PreprocessedAudio, decode_and_preprocess
from ai_engine.spectrogram import build_audio_visualizations, compute_model_log_mel


@dataclass
class DetectionOutput:
    classification: str  # GENUINE | POTENTIALLY_AI_GENERATED | INCONCLUSIVE
    confidence_score: float
    raw_ai_probability: float
    analysis_status: str  # COMPLETED | INCONCLUSIVE
    model_version: str
    is_validated_production: bool
    preprocessed: PreprocessedAudio
    feature_metrics: Dict[str, float]
    perceptual_hash: str
    embedding_vector: List[float]
    visualizations: Dict[str, Any]
    summary_explanation: str
    recommended_action: str


class InferenceEngine:
    """Thread-safe local PyTorch inference engine with checkpoint caching."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cached_path: Optional[str] = None
        self._model: Optional[VoiceGuardCNN] = None
        self._ckpt: Optional[Dict[str, Any]] = None
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    def _get_model(self, weights_path: Path) -> Tuple[VoiceGuardCNN, Dict[str, Any]]:
        resolved = str(weights_path.resolve())
        with self._lock:
            if self._model is not None and self._cached_path == resolved:
                return self._model, self._ckpt  # type: ignore[return-value]

            if not weights_path.exists():
                raise FileNotFoundError(
                    f"Trained model checkpoint not found at '{weights_path}'. "
                    "Run `python -m ai_engine.train_baseline` to build and evaluate the baseline model."
                )
            model, ckpt = load_checkpoint(weights_path, device=self._device)
            self._model = model
            self._ckpt = ckpt
            self._cached_path = resolved
            return model, ckpt

    def analyze(
        self,
        raw_bytes: bytes,
        *,
        weights_path: Path,
        model_version: str,
        is_validated_production: bool = False,
        max_bytes: int = 26_214_400,
        min_seconds: float = 0.5,
        max_seconds: float = 180.0,
        inconclusive_low: float = 0.38,
        inconclusive_high: float = 0.62,
    ) -> DetectionOutput:
        # 1. Validate, decode, and preprocess untrusted audio
        prep = decode_and_preprocess(
            raw_bytes,
            target_sr=16000,
            min_seconds=min_seconds,
            max_seconds=max_seconds,
            max_bytes=max_bytes,
        )

        # 2. Extract Log-Mel Spectrogram, 16 forensic features, perceptual fingerprint, & UI visuals
        mel_norm = compute_model_log_mel(prep.samples, sr=prep.sample_rate)
        feat_vec, feature_metrics = extract_forensic_features(prep.samples, sr=prep.sample_rate)
        p_hash, embedding_vec = compute_acoustic_fingerprint(prep.samples, sr=prep.sample_rate)
        visualizations = build_audio_visualizations(prep.samples, sr=prep.sample_rate)

        # 3. Load trained PyTorch model and run calibrated inference
        model, ckpt = self._get_model(weights_path)
        feat_mean = np.asarray(ckpt["feature_mean"], dtype=np.float32)
        feat_std = np.asarray(ckpt["feature_std"], dtype=np.float32)
        temperature = float(ckpt.get("temperature", 1.0))

        feat_norm = (feat_vec - feat_mean) / np.where(feat_std < 1e-6, 1.0, feat_std)
        feat_norm = np.clip(feat_norm, -8.0, 8.0)

        mel_tensor = torch.from_numpy(mel_norm).unsqueeze(0).unsqueeze(0).to(self._device)
        feat_tensor = torch.from_numpy(feat_norm).unsqueeze(0).to(self._device)

        with torch.no_grad():
            logit = float(model(mel_tensor, feat_tensor).item())

        scaled_logit = np.clip(logit / max(temperature, 1e-4), -40.0, 40.0)
        ai_prob = float(1.0 / (1.0 + np.exp(-scaled_logit)))

        # 4. Calibrated classification with explicit INCONCLUSIVE abstention
        quality_reasons: List[str] = []
        if prep.duration_seconds < 1.0:
            quality_reasons.append(f"short speech duration ({prep.duration_seconds:.2f}s < 1.0s)")
        if prep.snr_db < 6.0:
            quality_reasons.append(f"low estimated signal-to-noise ratio ({prep.snr_db:.1f} dB)")

        if quality_reasons or (inconclusive_low <= ai_prob <= inconclusive_high):
            classification = "INCONCLUSIVE"
            analysis_status = "INCONCLUSIVE"
            # Confidence reflects proximity to decision boundary (lower when near 0.5)
            confidence = float(max(0.25, 1.0 - abs(ai_prob - 0.5) * 2.0) * 0.55)
        elif ai_prob > inconclusive_high:
            classification = "POTENTIALLY_AI_GENERATED"
            analysis_status = "COMPLETED"
            confidence = float(ai_prob)
        else:
            classification = "GENUINE"
            analysis_status = "COMPLETED"
            confidence = float(1.0 - ai_prob)

        explanation, action = _build_explanation_and_action(
            classification=classification,
            ai_prob=ai_prob,
            confidence=confidence,
            prep=prep,
            metrics=feature_metrics,
            quality_reasons=quality_reasons,
            model_version=model_version,
            is_validated=is_validated_production,
        )

        return DetectionOutput(
            classification=classification,
            confidence_score=round(confidence, 4),
            raw_ai_probability=round(ai_prob, 4),
            analysis_status=analysis_status,
            model_version=model_version,
            is_validated_production=is_validated_production,
            preprocessed=prep,
            feature_metrics=feature_metrics,
            perceptual_hash=p_hash,
            embedding_vector=embedding_vec,
            visualizations=visualizations,
            summary_explanation=explanation,
            recommended_action=action,
        )


def _build_explanation_and_action(
    *,
    classification: str,
    ai_prob: float,
    confidence: float,
    prep: PreprocessedAudio,
    metrics: Dict[str, float],
    quality_reasons: List[str],
    model_version: str,
    is_validated: bool,
) -> Tuple[str, str]:
    hf_pct = metrics["high_freq_energy_ratio"] * 100.0
    jitter = metrics["pitch_jitter_std"]
    flatness = metrics["spectral_flatness_mean"]

    cues = (
        f"Acoustic diagnostics: high-frequency (>4 kHz) energy ratio is {hf_pct:.2f}%, "
        f"pitch frame jitter is {jitter:.2f} Hz, spectral flatness is {flatness:.4f}, "
        f"and estimated SNR is {prep.snr_db:.1f} dB over {prep.duration_seconds:.2f}s of active audio."
    )
    baseline_note = (
        ""
        if is_validated
        else f" [Note: Model {model_version} is a local baseline build not yet validated on ASVspoof/WaveFake.]"
    )

    if classification == "POTENTIALLY_AI_GENERATED":
        explanation = (
            f"VoiceGuardCNN detected spectral and prosodic patterns consistent with synthetic or cloned speech "
            f"(calibrated AI probability {ai_prob * 100:.1f}%, confidence {confidence * 100:.1f}%). {cues}{baseline_note}"
        )
        action = (
            "HIGH-RISK IMPERSONATION PRECAUTION: Do not transfer money, share credentials, or approve sensitive "
            "requests based on this audio alone. Independently verify the caller by dialing a previously known, "
            "trusted phone number or using an approved secondary channel. Treat this score as an investigative "
            "warning rather than definitive proof of fraud."
        )
    elif classification == "INCONCLUSIVE":
        reason_str = (
            "; ".join(quality_reasons)
            if quality_reasons
            else f"calibrated score ({ai_prob * 100:.1f}%) falls inside the uncertainty abstention band"
        )
        explanation = (
            f"Result marked INCONCLUSIVE because {reason_str}. Rather than forcing a potentially inaccurate label, "
            f"the detector abstained. {cues}{baseline_note}"
        )
        action = (
            "VERIFICATION ADVISED: Request a longer, clearer recording (>= 3 seconds, minimal background noise) "
            "and confirm the speaker's identity through an independent, trusted callback channel before acting."
        )
    else:
        explanation = (
            f"VoiceGuardCNN found spectral harmonic continuity and natural modulation cues consistent with genuine speech "
            f"(calibrated synthetic probability {ai_prob * 100:.1f}%, genuine confidence {confidence * 100:.1f}%). {cues}{baseline_note}"
        )
        action = (
            "STANDARD SECURITY HYGIENE: No synthetic-voice indicators crossed the risk threshold. For sensitive "
            "financial, academic, or executive authorizations, still confirm identity via standard multi-factor or "
            "callback verification."
        )

    return explanation, action


inference_engine = InferenceEngine()
