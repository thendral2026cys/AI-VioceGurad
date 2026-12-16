# AI-VoiceGuard System Architecture

## 1. Environment & Hardware Profile
Evaluated on target workstation:
- **CPU**: AMD Ryzen 7 7445HS (6 cores / 12 threads)
- **RAM**: 15.2 GiB
- **GPU**: NVIDIA GeForce RTX 4050 Laptop GPU (6 GB VRAM) + AMD Radeon 740M
- **Runtime**: Python 3.12.10, Node.js v22.16.0, npm 10.9.2
- **Local Services**: No system-wide PostgreSQL or FFmpeg binary detected. Therefore:
  - **Database Layer**: SQLAlchemy 2.0 ORM supporting both **PostgreSQL** (`DATABASE_URL=postgresql+psycopg://...`) for production deployment and zero-config **SQLite** (`sqlite:///...`) with WAL mode + foreign-key enforcement for local standalone execution.
  - **Audio Decoding**: Bundled **PyAV (`av`)** + **SoundFile (`soundfile`)** + **Librosa** so WAV, MP3, FLAC, OGG, and M4A decode locally in Python without requiring an external system `ffmpeg` binary.
  - **AI Model Sizing**: Lightweight Dual-Branch **VoiceGuardCNN** (4-block 2D Convolutional network over 64-band Log-Mel Spectrograms + MLP head over 16 forensic acoustic features, ~350K parameters). Runs real-time inference in < 100 ms on CPU and automatically utilizes CUDA if PyTorch GPU build is installed.

## 2. Layered Modular Architecture

```
+-----------------------------------------------------------------------+
|                     Frontend (React 19 + Vite + Tailwind)             |
|  Landing | Auth | SOC Dashboard | Detection Lab | Audio Analysis      |
|  Detection History | Threat Intel | Prevention Centre | Admin Panel   |
+-----------------------------------+-----------------------------------+
                                    | HTTPS / JSON + Multipart Audio
                                    | Bearer JWT + Security Headers
+-----------------------------------v-----------------------------------+
|                     Backend API (FastAPI + Pydantic v2)               |
|  [Security Middleware: CORS, Rate Limit, CSP/HSTS/XSS, Audit Logger]  |
|  Modules: auth | detection | history | threat_intel | prevention |    |
|           reports | admin | preferences                               |
+--------+--------------------------+-------------------------+---------+
         |                          |                         |
         v                          v                         v
+--------+---------+   +------------+------------+   +--------+--------+
|  AI Engine       |   | Relational Database     |   | Encrypted Store |
|  (Local Python)  |   | (PostgreSQL / SQLite)   |   | (AES-256-GCM)   |
|  - Validator     |   | - users                 |   | - storage/audio |
|  - Safe Decoder  |   | - detection_records     |   | - storage/repts |
|  - Preprocessor  |   | - audio_file_metadata   |   +-----------------+
|  - Features/MFCC |   | - audio_fingerprints    |
|  - VoiceGuardCNN |   | - detection_reports     |
|  - Calibrator    |   | - security_alerts       |
|  - Fingerprint   |   | - model_versions        |
+------------------+   | - audit_logs            |
                       | - user_preferences      |
                       +-------------------------+
```

## 3. Folder Structure

```
AI-VoiceGuard/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── layouts/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── charts/
│   │   └── App.jsx
│   ├── public/
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── database/
│   │   ├── security/
│   │   └── main.py
│   ├── ai_engine/
│   │   ├── preprocessing.py
│   │   ├── feature_extraction.py
│   │   ├── spectrogram.py
│   │   ├── model.py
│   │   ├── inference.py
│   │   └── evaluation.py
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── storage/
│   ├── audio/
│   └── reports/
├── datasets/
│   └── README.md
├── models/
│   └── README.md
├── docs/
│   ├── architecture.md
│   ├── database.md
│   └── security.md
├── DEVELOPMENT_STATUS.md
└── README.md
```

## 4. Detection Pipeline Flow
1. **Upload & Validation**: Verify MIME/extension, inspect raw magic bytes, enforce 25 MB limit, reject non-audio or polyglot files.
2. **Cryptographic & Perceptual Hashing**: Compute SHA-256 of raw bytes; after decoding, compute normalized acoustic fingerprint vector.
3. **Decoding & Preprocessing**: Decode to mono 16 kHz float32, validate speech duration (>= 0.5s, <= 180s), measure SNR/RMS energy, normalize amplitude.
4. **Feature Extraction**: Compute 64-band Log-Mel Spectrogram, 20 MFCCs (+ delta/delta-delta), spectral centroid/rolloff/flatness/bandwidth, ZCR, pitch contour variance, and high-frequency energy ratio.
5. **Model Inference & Calibration**: Run `VoiceGuardCNN` forward pass -> apply temperature scaling -> apply uncertainty band (`INCONCLUSIVE` if probability in `[0.38, 0.62]` or speech < 1.0s or SNR too low).
6. **Threat Intelligence & Persistence**: Match SHA-256 and perceptual fingerprint against prior suspicious detections; store metadata and report; store encrypted audio ONLY when explicit user retention consent is enabled.
