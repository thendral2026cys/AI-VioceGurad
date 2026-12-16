# AI-VoiceGuard Security Architecture & Threat Model

## 1. Authentication & Session Security
- **Password Hashing**: Argon2id via `argon2-cffi` (memory-hard, resistant to GPU/ASIC brute force). Plain-text passwords are never stored or logged.
- **Session Tokens**: Short-lived signed JWT (`HS256` with environment secret `JWT_SECRET_KEY`, `jti` token ID, expiration `exp`) delivered in HTTP-only cookie and/or `Authorization: Bearer` header, with server-side token revocation blocklist on logout.
- **RBAC**: Strict `user` and `admin` roles enforced via FastAPI dependencies (`get_current_user`, `require_admin`).

## 2. Untrusted Audio Upload Hardening
- **No Execution**: Uploaded files are never executed, passed to shells, or served with executable MIME types.
- **Content Inspection (Magic Bytes)**: Validates actual file headers (`RIFF....WAVE`, `ID3` / MPEG sync `0xFF 0xFB/F3/F2`, `fLaC`, `OggS`, `ftyp` MP4/M4A) rather than trusting file extensions or `Content-Type`.
- **Resource Limits**: Hard 25 MB upload limit (`MAX_UPLOAD_BYTES`) enforced during chunked streaming read; audio duration clamped (`0.5s` to `180s`) to prevent decompression bombs / memory exhaustion.
- **Sanitized Filenames**: Original filenames are stripped of path traversal characters (`../`, null bytes, control chars) before storage and display.

## 3. Data Privacy & At-Rest Encryption
- **Default Ephemeral Audio**: Voice recordings are processed in memory/temporary sandbox and deleted immediately unless the user explicitly enables `retain_audio_consent`.
- **At-Rest Encryption**: Retained audio files are encrypted with AES-256 (Fernet / AES-GCM using `ENCRYPTION_KEY`) before writing to `storage/audio/`. Only the owning user can decrypt and stream their retained recording.
- **Retention Expiry**: Configurable per-user and system-wide retention window with automated cleanup support.

## 4. API & Web Hardening
- **SQL Injection Prevention**: Parameterized SQLAlchemy ORM queries exclusively; zero raw string-interpolated SQL.
- **XSS & Header Hardening**: Middleware adds `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and strict `Content-Security-Policy`.
- **Rate Limiting**: `slowapi` rate limits on authentication (`/api/auth/*`) and heavy AI upload endpoints (`/api/detection/upload`).
- **CORS**: Explicit allowlist from `CORS_ORIGINS` env variable (no wildcard `*` with credentials).
- **Safe Error Handling & Logging**: Global exception handler masks stack traces in API responses; audit logs redact tokens, passwords, and file system paths.

## 5. Ethical & Forensic Safeguards
- **No Automated Accusation**: High-risk scores trigger verification recommendations (e.g., out-of-band callback to a known trusted number), never automated fraud accusations.
- **Honest Uncertainty**: Recordings with ambiguous confidence or poor audio quality return `INCONCLUSIVE`.
- **Fingerprint Boundaries**: Cryptographic SHA-256 matches identical files; acoustic perceptual similarity indicates matching acoustic characteristics, **not** proof of speaker identity.
