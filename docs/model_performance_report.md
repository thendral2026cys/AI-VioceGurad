# AI-VoiceGuard Model Performance Report

## 1. Hardware-Driven Model Selection
- **CPU**: AMD Ryzen 7 7445HS (6 cores / 12 threads)
- **RAM**: 15.23 GiB
- **GPU**: NVIDIA GeForce RTX 4050 Laptop GPU (6 GB VRAM); PyTorch `2.15.0+cpu` used for lightweight universal local deployment
- **Architecture**: `VoiceGuardCNN` — 4-stage 2D Convolutional backbone over `(1, 64, 128)` normalized Log-Mel Spectrograms fused with a 2-layer MLP over 16 forensic acoustic features (spectral centroid/bandwidth/rolloff/flatness, ZCR, `>4 kHz` high-frequency energy ratio, fundamental band ratio, pitch median & frame jitter, RMS delta std, MFCC delta variance).

## 2. Dataset & Data-Leakage Controls
- **Dataset**: Controlled Acoustic & Multi-TTS Baseline Corpus (`train=100`, `val=33`, `test=42` samples). Includes organic multi-formant vocal clips with micro-pitch jitter & breath aspiration vs. multiple synthetic vocoder variants + real spoken Windows SAPI TTS (`Microsoft David Desktop` in train, `Microsoft Zira Desktop` held out in val/test).
- **Leakage Prevention**:
  - Disjoint speaker fundamental frequency bands and disjoint TTS voices/sentences across train, validation, and test splits.
  - Feature standardization (`feature_mean`, `feature_std`) computed strictly on the training split and saved inside the `.pt` checkpoint.
  - Validation split used solely for early stopping and scalar temperature calibration (`T = 0.3145`).

## 3. Observed Baseline Metrics (`models/model_report_v1.0.0-baseline.json`)
- **Validation Set (`n = 33`)**: Accuracy `1.0`, Precision `1.0`, Recall `1.0`, F1 `1.0`, ROC-AUC `1.0`, Confusion Matrix `[[16, 0], [0, 17]]`
- **Held-Out Test Set (`n = 42`)**:
  - **Accuracy**: `1.0` (`20 TN`, `0 FP`, `0 FN`, `22 TP`)
  - **Precision**: `1.0`
  - **Recall**: `1.0`
  - **F1-Score**: `1.0`
  - **ROC-AUC**: `1.0`
  - **Calibration Temperature**: `0.3145`

## 4. Honest Experimental Status & Production Gap
> **CRITICAL DISTINCTION**: `is_validated_production = False`.
> These metrics reflect separation on the **42-sample controlled local baseline benchmark only** and do **NOT** represent real-world accuracy across unseen human speakers, background noise, telephony codecs, or modern neural voice cloners (e.g., ElevenLabs, XTTS-v2, OpenVoice).

To achieve validated production performance:
1. Obtain a properly licensed benchmark dataset (`ASVspoof 2019/2021 LA` or `WaveFake` — see [datasets/README.md](../datasets/README.md)).
2. Retrain via `python -m ai_engine.train_baseline --data-dir ..\datasets --version v1.1.0-asvspoof --epochs 20 --validated`.
3. Activate the validated model in the Admin Console.
