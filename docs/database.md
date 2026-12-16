# AI-VoiceGuard Database Design

## Overview
The database uses SQLAlchemy 2.0 declarative models compatible with both **PostgreSQL** and **SQLite**. All timestamps are UTC (`timezone=True`), primary keys use UUID strings (`CHAR(36)` / `UUID`), foreign keys enforce referential integrity (`ON DELETE CASCADE` or `RESTRICT` as appropriate), and every private detection query is strictly scoped by `user_id` on the backend.

## Tables

1. **`users`**
   - `id` (PK, UUID), `email` (unique, indexed), `username` (unique, indexed), `full_name`, `password_hash` (Argon2id), `role` (`user` | `admin`), `is_active`, `created_at`, `updated_at`, `last_login_at`.
2. **`user_preferences`**
   - `id` (PK), `user_id` (FK -> `users.id`, unique), `retain_audio_consent` (bool, default `False`), `retention_days` (int, default `7`), `auto_alert_high_risk` (bool, default `True`), `share_anonymized_hashes` (bool, default `True`), `updated_at`.
3. **`model_versions`**
   - `id` (PK), `version` (unique, indexed), `architecture`, `training_dataset`, `is_active`, `is_validated_production` (bool), `accuracy`, `precision`, `recall`, `f1_score`, `roc_auc`, `calibration_temperature`, `weights_path`, `notes`, `created_at`.
4. **`detection_records`**
   - `id` (PK), `user_id` (FK -> `users.id`, indexed), `model_version_id` (FK -> `model_versions.id`), `original_filename`, `classification` (`GENUINE` | `POTENTIALLY_AI_GENERATED` | `INCONCLUSIVE`), `confidence_score` (float 0..1), `raw_ai_probability` (float 0..1), `analysis_status` (`COMPLETED` | `FAILED` | `INCONCLUSIVE`), `duration_seconds`, `is_retained` (bool), `encrypted_audio_path` (nullable), `retention_expires_at` (nullable), `is_duplicate_match` (bool), `matched_record_id` (nullable FK), `created_at` (indexed).
5. **`audio_file_metadata`**
   - `id` (PK), `detection_id` (FK -> `detection_records.id`, unique), `mime_type`, `detected_container`, `file_size_bytes`, `sample_rate`, `channels`, `bit_depth_or_codec`, `snr_db`, `rms_energy`, `preprocessing_summary` (JSON).
6. **`audio_fingerprints`**
   - `id` (PK), `detection_id` (FK -> `detection_records.id`, unique), `sha256_hash` (indexed), `perceptual_hash` (indexed), `embedding_vector_json` (JSON list of L2-normalized acoustic embedding floats), `is_suspicious` (bool, indexed), `first_seen_at`, `last_seen_at`, `seen_count`.
   - Note: `sha256_hash` identifies byte-identical files. `perceptual_hash` / `embedding_vector_json` measures acoustic similarity across re-encodings and **never** claims to prove speaker identity.
7. **`detection_reports`**
   - `id` (PK), `detection_id` (FK -> `detection_records.id`, unique), `summary_explanation`, `recommended_action`, `feature_metrics_json` (JSON), `waveform_json` (JSON downsampled waveform), `spectrogram_json` (JSON 2D matrix), `mfcc_json` (JSON 2D matrix), `frequency_spectrum_json` (JSON), `created_at`.
8. **`security_alerts`**
   - `id` (PK), `user_id` (FK -> `users.id`, indexed), `detection_id` (FK -> `detection_records.id`, nullable), `severity` (`LOW` | `MEDIUM` | `HIGH` | `CRITICAL`), `alert_type` (`AI_CLONE_SUSPECTED` | `DUPLICATE_SUSPICIOUS_AUDIO` | `SIMILAR_SUSPICIOUS_AUDIO` | `INCIDENT_REPORT`), `title`, `description`, `recommended_verification`, `status` (`OPEN` | `ACKNOWLEDGED` | `RESOLVED` | `DISMISSED`), `reporter_notes`, `created_at`, `updated_at`.
9. **`audit_logs`**
   - `id` (PK), `actor_user_id` (FK -> `users.id`, nullable, indexed), `action` (indexed), `resource_type`, `resource_id`, `ip_address`, `user_agent`, `status` (`SUCCESS` | `FAILURE` | `DENIED`), `details_json` (sanitized JSON, never stores secrets/passwords/tokens), `created_at` (indexed).

## Privacy & Isolation Guarantees
- Every query on `detection_records`, `detection_reports`, `audio_file_metadata`, and `security_alerts` filters by `user_id == current_user.id`.
- Admins have access to system-wide aggregate counts, system health, model versions, retention policy defaults, incident summaries, and audit logs — **not** raw private user audio files unless explicit consent/incident review flags are enabled.
