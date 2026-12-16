"""SQLAlchemy relational database models for AI-VoiceGuard."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=new_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="user")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    preferences = relationship("UserPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")
    detections = relationship("DetectionRecord", back_populates="user", cascade="all, delete-orphan")
    alerts = relationship("SecurityAlert", back_populates="user", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
    )


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    retain_audio_consent = Column(Boolean, nullable=False, default=False)
    retention_days = Column(Integer, nullable=False, default=7)
    auto_alert_high_risk = Column(Boolean, nullable=False, default=True)
    share_anonymized_hashes = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="preferences")

    __table_args__ = (
        CheckConstraint("retention_days >= 1 AND retention_days <= 365", name="ck_pref_retention_days"),
    )


class SystemPolicy(Base):
    __tablename__ = "system_policies"

    id = Column(String(36), primary_key=True, default=new_uuid)
    default_retention_days = Column(Integer, nullable=False, default=7)
    max_retention_days = Column(Integer, nullable=False, default=90)
    allow_user_audio_retention = Column(Boolean, nullable=False, default=True)
    require_explicit_consent = Column(Boolean, nullable=False, default=True)
    inconclusive_low_threshold = Column(Float, nullable=False, default=0.38)
    inconclusive_high_threshold = Column(Float, nullable=False, default=0.62)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id = Column(String(36), primary_key=True, default=new_uuid)
    version = Column(String(64), unique=True, nullable=False, index=True)
    architecture = Column(String(120), nullable=False)
    training_dataset = Column(String(255), nullable=False)
    is_active = Column(Boolean, nullable=False, default=False, index=True)
    is_validated_production = Column(Boolean, nullable=False, default=False)
    accuracy = Column(Float, nullable=True)
    precision = Column(Float, nullable=True)
    recall = Column(Float, nullable=True)
    f1_score = Column(Float, nullable=True)
    roc_auc = Column(Float, nullable=True)
    calibration_temperature = Column(Float, nullable=False, default=1.0)
    weights_path = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class DetectionRecord(Base):
    __tablename__ = "detection_records"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    model_version_id = Column(String(36), ForeignKey("model_versions.id", ondelete="RESTRICT"), nullable=False)
    original_filename = Column(String(255), nullable=False)
    classification = Column(String(32), nullable=False, index=True)
    confidence_score = Column(Float, nullable=False)
    raw_ai_probability = Column(Float, nullable=False)
    analysis_status = Column(String(24), nullable=False, default="COMPLETED")
    duration_seconds = Column(Float, nullable=False)
    is_retained = Column(Boolean, nullable=False, default=False)
    encrypted_audio_path = Column(String(255), nullable=True)
    retention_expires_at = Column(DateTime(timezone=True), nullable=True)
    is_duplicate_match = Column(Boolean, nullable=False, default=False)
    matched_record_id = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    user = relationship("User", back_populates="detections")
    model_version = relationship("ModelVersion")
    audio_metadata = relationship("AudioFileMetadata", back_populates="detection", uselist=False, cascade="all, delete-orphan")
    fingerprint = relationship("AudioFingerprint", back_populates="detection", uselist=False, cascade="all, delete-orphan")
    report = relationship("DetectionReport", back_populates="detection", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint(
            "classification IN ('GENUINE', 'POTENTIALLY_AI_GENERATED', 'INCONCLUSIVE')",
            name="ck_detection_classification",
        ),
        CheckConstraint(
            "analysis_status IN ('COMPLETED', 'FAILED', 'INCONCLUSIVE')",
            name="ck_detection_status",
        ),
        CheckConstraint("confidence_score >= 0.0 AND confidence_score <= 1.0", name="ck_confidence_range"),
        Index("ix_detection_user_created", "user_id", "created_at"),
    )


class AudioFileMetadata(Base):
    __tablename__ = "audio_file_metadata"

    id = Column(String(36), primary_key=True, default=new_uuid)
    detection_id = Column(String(36), ForeignKey("detection_records.id", ondelete="CASCADE"), unique=True, nullable=False)
    mime_type = Column(String(64), nullable=False)
    detected_container = Column(String(32), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    sample_rate = Column(Integer, nullable=False)
    channels = Column(Integer, nullable=False)
    codec_info = Column(String(64), nullable=False)
    snr_db = Column(Float, nullable=True)
    rms_energy = Column(Float, nullable=True)
    preprocessing_summary = Column(JSON, nullable=False, default=dict)

    detection = relationship("DetectionRecord", back_populates="audio_metadata")


class AudioFingerprint(Base):
    __tablename__ = "audio_fingerprints"

    id = Column(String(36), primary_key=True, default=new_uuid)
    detection_id = Column(String(36), ForeignKey("detection_records.id", ondelete="CASCADE"), unique=True, nullable=False)
    sha256_hash = Column(String(64), nullable=False, index=True)
    perceptual_hash = Column(String(128), nullable=False, index=True)
    embedding_vector_json = Column(JSON, nullable=False, default=list)
    is_suspicious = Column(Boolean, nullable=False, default=False, index=True)
    first_seen_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_seen_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    seen_count = Column(Integer, nullable=False, default=1)

    detection = relationship("DetectionRecord", back_populates="fingerprint")


class DetectionReport(Base):
    __tablename__ = "detection_reports"

    id = Column(String(36), primary_key=True, default=new_uuid)
    detection_id = Column(String(36), ForeignKey("detection_records.id", ondelete="CASCADE"), unique=True, nullable=False)
    summary_explanation = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=False)
    feature_metrics_json = Column(JSON, nullable=False, default=dict)
    waveform_json = Column(JSON, nullable=False, default=list)
    spectrogram_json = Column(JSON, nullable=False, default=dict)
    mfcc_json = Column(JSON, nullable=False, default=dict)
    frequency_spectrum_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    detection = relationship("DetectionRecord", back_populates="report")


class SecurityAlert(Base):
    __tablename__ = "security_alerts"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    detection_id = Column(String(36), ForeignKey("detection_records.id", ondelete="SET NULL"), nullable=True)
    severity = Column(String(16), nullable=False, default="MEDIUM")
    alert_type = Column(String(40), nullable=False)
    title = Column(String(180), nullable=False)
    description = Column(Text, nullable=False)
    recommended_verification = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="OPEN", index=True)
    reporter_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="alerts")

    __table_args__ = (
        CheckConstraint("severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')", name="ck_alert_severity"),
        CheckConstraint("status IN ('OPEN', 'ACKNOWLEDGED', 'RESOLVED', 'DISMISSED')", name="ck_alert_status"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    actor_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(80), nullable=False, index=True)
    resource_type = Column(String(60), nullable=False)
    resource_id = Column(String(64), nullable=True)
    ip_address = Column(String(64), nullable=True)
    user_agent = Column(String(255), nullable=True)
    status = Column(String(16), nullable=False, default="SUCCESS")
    details_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(String(36), primary_key=True, default=new_uuid)
    jti = Column(String(64), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
