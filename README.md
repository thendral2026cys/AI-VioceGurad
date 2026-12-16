# AI-VoiceGuard — AI Voice Cloning Detection & Prevention System

A full-stack, cybersecurity-themed prototype built with **React + Tailwind CSS**, **FastAPI**, **SQLAlchemy (PostgreSQL / SQLite)**, **Librosa**, and **PyTorch** to screen voice recordings for potential AI cloning, inspect acoustic forensics (waveforms, spectrograms, MFCCs), track previously encountered suspicious recordings, and guide safe out-of-band impersonation verification.

---

## 1. Key Capabilities & Pages (9 Application Pages)
1. **Landing Page (`/`)**: System overview, impersonation threat context, pipeline architecture, navigation to login/registration.
2. **Authentication (`/login`, `/register`)**: Argon2id password hashing, JWT sessions with logout revocation, protected routes, RBAC (`user`, `admin`).
3. **Main Security Dashboard (`/dashboard`)**: Live KPIs, 14-day stacked classification trends, recent suspicious recordings, threat alerts, and active model telemetry computed strictly from the relational database.
4. **AI Voice Detection Lab (`/detect`)**: Drag-and-drop audio upload (WAV, MP3, FLAC, OGG, AIFF), magic-byte & size validation, local audio playback, explicit retention consent, upload/analysis progress, calibrated verdict (`GENUINE`, `POTENTIALLY_AI_GENERATED`, `INCONCLUSIVE`), duplicate/similarity warning, and verification guidance.
5. **Audio Analysis (`/analysis/:id`)**: Interactive time-domain waveform canvas, 2D Log-Mel spectrogram heatmap, averaged FFT frequency spectrum chart, 20-coefficient MFCC heatmap, preprocessing summary, and 16 forensic acoustic metrics.
6. **Detection History (`/history`)**: Searchable, filterable, sortable, paginated per-user history with JSON/CSV report export, deletion, and user privacy/retention preferences.
7. **Threat Intelligence (`/threat-intel`)**: Cryptographic SHA-256 hash lookup, perceptual acoustic similarity registry, first-seen / last-seen timestamps, and forensic boundary disclaimers.
8. **Security & Prevention Centre (`/prevention`)**: Suspicious recording alerts, impersonation incident reporting, alert status workflow, and verification playbooks (Family, Executive/Finance, Campus).
9. **Admin Dashboard (`/admin`)**: Strictly role-protected (`role === 'admin'`) system-wide telemetry, DB & model health, user access control, model version registry, retention/calibration policy configuration, incident overview, and sanitized audit logs.

---

## 2. Quickstart — Step-by-Step Execution

### Prerequisites
- Python 3.12+
- Node.js 22+ & npm 10+
- Optional: PostgreSQL 15+ (if not installed locally, SQLite with WAL mode + foreign keys is configured out of the box).

### Step 1: Configure Backend Environment
```powershell
cd AI-VoiceGuard\backend
copy .env.example .env
```
Edit `.env` to set strong `JWT_SECRET_KEY` and `ENCRYPTION_KEY` values (see `.env.example` for Python one-liners).

### Step 2: Install Backend Dependencies & Train/Verify Baseline Model
```powershell
cd AI-VoiceGuard\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Train & evaluate local baseline VoiceGuardCNN (saves weights & report to ../models/)
.\.venv\Scripts\python.exe -m ai_engine.train_baseline --epochs 18
```

### Step 3: Database Setup
- **Local Zero-Config SQLite (Default)**: Automatically initialized on backend startup at `storage/voiceguard.db`.
- **PostgreSQL (Production)**:
  1. Create database and user:
     ```sql
     CREATE USER voiceguard WITH PASSWORD 'STRONG_PASSWORD';
     CREATE DATABASE voiceguard OWNER voiceguard;
     ```
  2. Update `DATABASE_URL` in `backend/.env`:
     ```env
     DATABASE_URL=postgresql+psycopg://voiceguard:STRONG_PASSWORD@localhost:5432/voiceguard
     ```
  3. On startup, SQLAlchemy creates all tables (`users`, `user_preferences`, `system_policies`, `model_versions`, `detection_records`, `audio_file_metadata`, `audio_fingerprints`, `detection_reports`, `security_alerts`, `audit_logs`, `revoked_tokens`) and seeds the baseline model metadata + bootstrap admin.

### Step 4: Start Backend API Server
```powershell
cd AI-VoiceGuard\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
API docs available at `http://127.0.0.1:8000/docs`.

### Step 5: Install & Start Frontend
```powershell
cd AI-VoiceGuard\frontend
npm install
npm run dev
```
Open **`http://127.0.0.1:5173`** in your browser.

### Default Bootstrap Admin (Development Only)
Configured in `backend/.env` / `.env.example`:
- **Username**: `soc_admin`
- **Password**: `AdminGuard!2026` *(change immediately in `.env` before any non-local deployment)*

---

## 3. Running Tests & Security Audits
```powershell
# Backend unit, AI pipeline, isolation, encryption & RBAC tests
cd AI-VoiceGuard\backend
.\.venv\Scripts\python.exe -m pytest -v

# Dependency vulnerability audits
.\.venv\Scripts\python.exe -m pip_audit
cd ..\frontend
npm audit --omit=dev
```

---

## 4. Important Scientific & Security Disclaimers
- **Baseline Model Scope**: `v1.0.0-baseline` is an experimental baseline trained on a controlled local acoustic and Windows TTS benchmark (`is_validated_production = False`). For production deepfake accuracy claims, train on external speaker-disjoint datasets (`ASVspoof 2019/2021 LA`, `WaveFake`) as documented in [datasets/README.md](datasets/README.md).
- **No Automated Fraud Accusation**: Detection scores are probabilistic indicators; always verify sensitive requests through an independent trusted callback channel.
- **Fingerprint Boundaries**: SHA-256 detects identical files; acoustic perceptual similarity detects similar audio across re-encodes, **not** speaker identity.
