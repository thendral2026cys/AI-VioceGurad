"""Pydantic schemas for detection, analysis, history, dashboard, threat intel, prevention, and admin."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class MatchWarningOut(BaseModel):
    matched: bool = False
    match_type: Optional[str] = None  # EXACT_SHA256 | ACOUSTIC_SIMILARITY
    similarity_score: Optional[float] = None
    matched_record_id: Optional[str] = None
    first_seen_at: Optional[datetime] = None
    last_seen_at: Optional[datetime] = None
    seen_count: int = 1
    warning_message: Optional[str] = None


class AudioMetadataOut(BaseModel):
    mime_type: str
    detected_container: str
    file_size_bytes: int
    sample_rate: int
    channels: int
    codec_info: str
    snr_db: Optional[float] = None
    rms_energy: Optional[float] = None
    preprocessing_summary: Dict[str, Any] = Field(default_factory=dict)

    model_config = {"from_attributes": True}


class FingerprintOut(BaseModel):
    sha256_hash: str
    perceptual_hash: str
    is_suspicious: bool
    first_seen_at: datetime
    last_seen_at: datetime
    seen_count: int

    model_config = {"from_attributes": True}


class DetectionReportOut(BaseModel):
    summary_explanation: str
    recommended_action: str
    feature_metrics_json: Dict[str, Any]
    waveform_json: List[Dict[str, Any]]
    spectrogram_json: Dict[str, Any]
    mfcc_json: Dict[str, Any]
    frequency_spectrum_json: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class DetectionSummaryOut(BaseModel):
    id: str
    user_id: str
    original_filename: str
    classification: str
    confidence_score: float
    raw_ai_probability: float
    analysis_status: str
    duration_seconds: float
    is_retained: bool
    retention_expires_at: Optional[datetime] = None
    is_duplicate_match: bool
    matched_record_id: Optional[str] = None
    model_version: str
    is_validated_production: bool = False
    created_at: datetime


class DetectionDetailOut(DetectionSummaryOut):
    audio_metadata: Optional[AudioMetadataOut] = None
    fingerprint: Optional[FingerprintOut] = None
    report: Optional[DetectionReportOut] = None
    match_warning: MatchWarningOut = Field(default_factory=MatchWarningOut)


class HistoryListResponse(BaseModel):
    items: List[DetectionSummaryOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class TrendPoint(BaseModel):
    date: str
    total: int
    genuine: int
    ai_generated: int
    inconclusive: int


class SecurityAlertOut(BaseModel):
    id: str
    user_id: str
    detection_id: Optional[str] = None
    severity: str
    alert_type: str
    title: str
    description: str
    recommended_verification: str
    status: str
    reporter_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ModelVersionOut(BaseModel):
    id: str
    version: str
    architecture: str
    training_dataset: str
    is_active: bool
    is_validated_production: bool
    accuracy: Optional[float] = None
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = None
    roc_auc: Optional[float] = None
    calibration_temperature: float
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DashboardStatsResponse(BaseModel):
    total_analyzed: int
    genuine_count: int
    ai_generated_count: int
    inconclusive_count: int
    duplicate_matches_count: int
    open_alerts_count: int
    trends: List[TrendPoint]
    recent_suspicious: List[DetectionSummaryOut]
    recent_alerts: List[SecurityAlertOut]
    active_model: Optional[ModelVersionOut] = None
    model_report_metrics: Optional[Dict[str, Any]] = None


class ThreatMatchOut(BaseModel):
    detection_id: str
    original_filename: str
    classification: str
    confidence_score: float
    sha256_hash: str
    perceptual_hash: str
    is_suspicious: bool
    is_duplicate_match: bool
    matched_record_id: Optional[str] = None
    first_seen_at: datetime
    last_seen_at: datetime
    seen_count: int
    created_at: datetime


class ThreatIntelResponse(BaseModel):
    tracked_suspicious_count: int
    duplicate_match_events: int
    records: List[ThreatMatchOut]
    technical_disclaimer: str


class HashCheckRequest(BaseModel):
    sha256_hash: str = Field(min_length=64, max_length=64, pattern=r"^[a-fA-F0-9]{64}$")


class HashCheckResponse(BaseModel):
    found: bool
    match_count: int
    is_suspicious: bool
    first_seen_at: Optional[datetime] = None
    last_seen_at: Optional[datetime] = None
    message: str


class IncidentReportCreate(BaseModel):
    detection_id: Optional[str] = None
    severity: str = Field(default="HIGH", pattern=r"^(LOW|MEDIUM|HIGH|CRITICAL)$")
    title: str = Field(min_length=4, max_length=180)
    description: str = Field(min_length=10, max_length=2000)
    impersonated_context: Optional[str] = Field(default=None, max_length=120)


class AlertUpdate(BaseModel):
    status: str = Field(pattern=r"^(OPEN|ACKNOWLEDGED|RESOLVED|DISMISSED)$")
    reporter_notes: Optional[str] = Field(default=None, max_length=1000)


class AdminUserOut(BaseModel):
    id: str
    email: str
    username: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None
    detection_count: int = 0


class AdminUserUpdate(BaseModel):
    role: Optional[str] = Field(default=None, pattern=r"^(user|admin)$")
    is_active: Optional[bool] = None


class SystemPolicyOut(BaseModel):
    default_retention_days: int
    max_retention_days: int
    allow_user_audio_retention: bool
    require_explicit_consent: bool
    inconclusive_low_threshold: float
    inconclusive_high_threshold: float
    updated_at: datetime

    model_config = {"from_attributes": True}


class SystemPolicyUpdate(BaseModel):
    default_retention_days: Optional[int] = Field(default=None, ge=1, le=365)
    max_retention_days: Optional[int] = Field(default=None, ge=1, le=365)
    allow_user_audio_retention: Optional[bool] = None
    require_explicit_consent: Optional[bool] = None
    inconclusive_low_threshold: Optional[float] = Field(default=None, ge=0.1, le=0.49)
    inconclusive_high_threshold: Optional[float] = Field(default=None, ge=0.51, le=0.9)


class AuditLogOut(BaseModel):
    id: str
    actor_user_id: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    ip_address: Optional[str] = None
    status: str
    details_json: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}
