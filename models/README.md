# AI Models Directory (`models/`)

## Active Model Architecture: `VoiceGuardCNN`
- **Input Branch A (Spectral)**: `1 x 64 x 128` Log-Mel Spectrogram (16 kHz, `n_fft=1024`, `hop_length=256`, 64 Mel bands, 4-second standardized window).
- **Input Branch B (Forensic Acoustics)**: 16-dimensional standardized acoustic vector (spectral centroid mean/std, bandwidth, rolloff, flatness, ZCR, high-frequency energy ratio `>4 kHz`, pitch contour jitter/variance, MFCC variance statistics).
- **Network**: 4-stage 2D CNN (BatchNorm + ReLU + MaxPool + AdaptiveAvgPool2d) fused with a 2-layer MLP acoustic head -> calibrated binary logit via temperature scaling (`T`).
- **Decision Policy**:
  - `raw_prob < 0.38` -> `GENUINE`
  - `raw_prob > 0.62` -> `POTENTIALLY_AI_GENERATED`
  - `0.38 <= raw_prob <= 0.62` (or speech < 1.0s / low SNR) -> `INCONCLUSIVE`

## Baseline vs. Validated Production Distinction
- **`v1.0.0-baseline`**: Trained locally with strict train/val/test separation on our reproducible controlled speech-synthesis vs. natural acoustic benchmark (`backend/ai_engine/train_baseline.py`). Marked `is_validated_production = False` in the database and UI.
- To promote a model trained on ASVspoof / WaveFake to validated status, train via `ai_engine.train_baseline --data-dir ... --validated` and register/activate it in the Admin Dashboard.
