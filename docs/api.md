# AI-VoiceGuard REST API Documentation

Base URL: `/api` (FastAPI OpenAPI interactive docs available at `/docs` when running).  
Authentication: Bearer JWT (`Authorization: Bearer <token>`) or HTTP-only cookie `vg_access_token`.

## 1. Authentication & Preferences (`/api/auth`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/register` | Public (rate-limited 10/min) | Register new user with Argon2id password hash, create default privacy preferences, return JWT. |
| POST | `/api/auth/login` | Public (rate-limited 15/min) | Authenticate by email or username, audit-log attempt, return JWT. |
| POST | `/api/auth/logout` | User | Revoke current JWT `jti` in `revoked_tokens` and clear cookie. |
| GET | `/api/auth/me` | User | Return authenticated user profile. |
| GET | `/api/auth/preferences` | User | Fetch user retention consent & alert preferences. |
| PUT | `/api/auth/preferences` | User | Update `retain_audio_consent`, `retention_days`, `auto_alert_high_risk`, `share_anonymized_hashes`. |

## 2. Voice Detection & Analysis (`/api/detection`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/api/detection/upload` | User (rate-limited 20/min) | Multipart upload (`file`, optional `retain_audio`). Validates magic bytes & size, decodes to 16 kHz mono, runs `VoiceGuardCNN`, checks SHA-256 & acoustic similarity, stores metadata/report/encrypted audio, returns full analysis. |
| GET | `/api/detection/{id}` | Owner | Retrieve detection verdict, metadata, fingerprint, match warning, and visualization matrices. |
| GET | `/api/detection/{id}/audio` | Owner | Decrypt and stream retained audio recording if retention consent was active and unexpired. |

## 3. Detection History & Reports (`/api/history`, `/api/reports`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/api/history` | User | Paginated, searchable, filterable history (`search`, `classification`, `date_from`, `date_to`, `sort_by`, `sort_dir`, `page`, `page_size`). Strictly scoped to `current_user.id`. |
| DELETE | `/api/history/{id}` | Owner | Permanently delete detection record and any encrypted audio file on disk. |
| GET | `/api/reports/{id}` | Owner | Retrieve full detection report. |
| GET | `/api/reports/{id}/export` | Owner | Export sanitized report as `json` or `csv` (`?format=json|csv`). |

## 4. Dashboard (`/api/dashboard`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/api/dashboard/statistics` | User | Real DB totals, 14-day time series, recent suspicious records, alerts, active model info, and model evaluation JSON. |

## 5. Threat Intelligence (`/api/threat-intel`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/api/threat-intel/matches` | User | List user's fingerprinted recordings with `first_seen_at`, `last_seen_at`, `seen_count`, and duplicate indicators. |
| POST | `/api/threat-intel/check-hash` | User | Look up a 64-char SHA-256 hex digest against user's records & shared suspicious hashes. |

## 6. Security & Prevention (`/api/prevention`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/api/prevention/alerts` | User | List user's security alerts & submitted incident reports. |
| POST | `/api/prevention/incidents` | User | Submit an impersonation incident report. |
| PATCH | `/api/prevention/alerts/{id}` | Owner | Update alert status (`OPEN`, `ACKNOWLEDGED`, `RESOLVED`, `DISMISSED`) and notes. |
| GET | `/api/prevention/playbooks` | Public/User | Retrieve structured out-of-band verification playbooks. |

## 7. Admin Console (`/api/admin`) — Requires `role == 'admin'`
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/api/admin/overview` | Admin | Aggregate system counts (no private user audio exposure). |
| GET | `/api/admin/health` | Admin | Database connectivity, PyTorch version/device, and model weights readiness. |
| GET | `/api/admin/users` | Admin | List registered accounts and scan counts. |
| PATCH | `/api/admin/users/{id}` | Admin | Activate/deactivate or update role (cannot self-demote/disable). |
| GET | `/api/admin/incidents` | Admin | View recent system alerts/incidents metadata. |
| GET | `/api/admin/audit-logs` | Admin | Filterable security audit logs. |
| GET | `/api/admin/models` | Admin | List registered AI model versions and evaluation metrics. |
| POST | `/api/admin/models/{id}/activate` | Admin | Switch active inference model version. |
| GET / PUT | `/api/admin/retention-policy` | Admin | View or update global retention limits and inconclusive thresholds. |
