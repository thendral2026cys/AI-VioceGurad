"""Core detection orchestration: inference, duplicate/fingerprint matching, encrypted retention, alerts."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ai_engine.feature_extraction import cosine_similarity
from ai_engine.inference import DetectionOutput, inference_engine
from app.core.config import get_settings
from app.models.tables import (
    AudioFileMetadata,
    AudioFingerprint,
    DetectionRecord,
    DetectionReport,
    ModelVersion,
    SecurityAlert,
    SystemPolicy,
    User,
    UserPreference,
)
from app.schemas.detection import (
    AudioMetadataOut,
    DetectionDetailOut,
    DetectionReportOut,
    FingerprintOut,
    MatchWarningOut,
)
from app.security.auth_utils import encrypt_bytes, sanitize_filename
from app.services.audit_service import log_audit_event


def _find_known_match(
    db: Session,
    *,
    user_id: str,
    sha256_hash: str,
    embedding: list[float],
) -> MatchWarningOut:
    """
    Search prior suspicious or user-owned detections for:
      1. Exact SHA-256 cryptographic file match.
      2. Acoustic perceptual similarity (>= 0.94 cosine similarity) against suspicious recordings.
    Never exposes another user's private filename or record details.
    """
    # Query user's own fingerprints OR shared suspicious fingerprints (where owner consented to hash sharing)
    candidates = (
        db.query(AudioFingerprint, DetectionRecord, UserPreference)
        .join(DetectionRecord, AudioFingerprint.detection_id == DetectionRecord.id)
        .outerjoin(UserPreference, UserPreference.user_id == DetectionRecord.user_id)
        .filter(
            or_(
                DetectionRecord.user_id == user_id,
                (AudioFingerprint.is_suspicious.is_(True)) & (UserPreference.share_anonymized_hashes.is_(True)),
            )
        )
        .order_by(AudioFingerprint.first_seen_at.asc())
        .all()
    )

    # 1. Exact SHA-256 match
    for fp, rec, _pref in candidates:
        if fp.sha256_hash == sha256_hash:
            fp.last_seen_at = datetime.now(timezone.utc)
            fp.seen_count += 1
            is_own = rec.user_id == user_id
            msg = (
                f"EXACT FILE MATCH: An identical recording (SHA-256) was previously analyzed "
                f"{fp.seen_count} time(s) (first seen {fp.first_seen_at.strftime('%Y-%m-%d %H:%M UTC')}). "
                f"Prior classification: {rec.classification}. Note: Identical hashes only prove identical file bytes, "
                f"not speaker identity."
            )
            return MatchWarningOut(
                matched=True,
                match_type="EXACT_SHA256",
                similarity_score=1.0,
                matched_record_id=rec.id if is_own else None,
                first_seen_at=fp.first_seen_at,
                last_seen_at=fp.last_seen_at,
                seen_count=fp.seen_count,
                warning_message=msg,
            )

    # 2. Perceptual acoustic similarity against suspicious recordings
    best_sim = 0.0
    best_fp: Optional[AudioFingerprint] = None
    best_rec: Optional[DetectionRecord] = None
    for fp, rec, _pref in candidates:
        if not fp.is_suspicious:
            continue
        sim = cosine_similarity(embedding, fp.embedding_vector_json or [])
        if sim > best_sim:
            best_sim = sim
            best_fp = fp
            best_rec = rec

    if best_fp is not None and best_rec is not None and best_sim >= 0.94:
        best_fp.last_seen_at = datetime.now(timezone.utc)
        best_fp.seen_count += 1
        is_own = best_rec.user_id == user_id
        msg = (
            f"SIMILAR SUSPICIOUS AUDIO DETECTED ({best_sim * 100:.1f}% acoustic similarity): "
            f"This clip shares strong spectral/MFCC characteristics with a previously flagged suspicious recording "
            f"(first seen {best_fp.first_seen_at.strftime('%Y-%m-%d %H:%M UTC')}). Acoustic similarity does NOT prove "
            f"speaker identity or fraud on its own—perform independent verification."
        )
        return MatchWarningOut(
            matched=True,
            match_type="ACOUSTIC_SIMILARITY",
            similarity_score=round(best_sim, 4),
            matched_record_id=best_rec.id if is_own else None,
            first_seen_at=best_fp.first_seen_at,
            last_seen_at=best_fp.last_seen_at,
            seen_count=best_fp.seen_count,
            warning_message=msg,
        )

    return MatchWarningOut(matched=False)


def process_audio_upload(
    db: Session,
    *,
    user: User,
    filename: str,
    raw_bytes: bytes,
    retain_audio_requested: Optional[bool],
    request: Request,
) -> DetectionDetailOut:
    settings = get_settings()
    safe_name = sanitize_filename(filename)

    policy = db.query(SystemPolicy).first()
    low_thresh = policy.inconclusive_low_threshold if policy else 0.38
    high_thresh = policy.inconclusive_high_threshold if policy else 0.62

    active_model = db.query(ModelVersion).filter(ModelVersion.is_active.is_(True)).first()
    if not active_model:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No active AI detection model is configured.",
        )

    weights_path = Path(active_model.weights_path) if active_model.weights_path else (settings.model_path / f"voiceguard_cnn_{active_model.version}.pt")
    if not weights_path.is_absolute():
        weights_path = (settings.model_path / weights_path.name).resolve()

    try:
        ai_out: DetectionOutput = inference_engine.analyze(
            raw_bytes,
            weights_path=weights_path,
            model_version=active_model.version,
            is_validated_production=active_model.is_validated_production,
            max_bytes=settings.MAX_UPLOAD_BYTES,
            min_seconds=settings.MIN_AUDIO_SECONDS,
            max_seconds=settings.MAX_AUDIO_SECONDS,
            inconclusive_low=low_thresh,
            inconclusive_high=high_thresh,
        )
    except ValueError as exc:
        log_audit_event(
            db,
            action="DETECTION_REJECTED",
            resource_type="detection",
            actor_user_id=user.id,
            status="FAILURE",
            request=request,
            details={"reason": str(exc)},
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    # Check known recording / threat intelligence match
    match_info = _find_known_match(
        db,
        user_id=user.id,
        sha256_hash=ai_out.preprocessed.sha256_hash,
        embedding=ai_out.embedding_vector,
    )

    # Determine explicit audio retention consent
    prefs = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    user_default_consent = prefs.retain_audio_consent if prefs else False
    retention_days = prefs.retention_days if prefs else settings.DEFAULT_RETENTION_DAYS
    policy_allows = policy.allow_user_audio_retention if policy else True

    should_retain = bool(
        policy_allows and (retain_audio_requested if retain_audio_requested is not None else user_default_consent)
    )

    record = DetectionRecord(
        user_id=user.id,
        model_version_id=active_model.id,
        original_filename=safe_name,
        classification=ai_out.classification,
        confidence_score=ai_out.confidence_score,
        raw_ai_probability=ai_out.raw_ai_probability,
        analysis_status=ai_out.analysis_status,
        duration_seconds=ai_out.preprocessed.duration_seconds,
        is_retained=should_retain,
        is_duplicate_match=match_info.matched,
        matched_record_id=match_info.matched_record_id,
    )
    db.add(record)
    db.flush()

    if should_retain:
        enc_bytes = encrypt_bytes(raw_bytes)
        enc_file = settings.audio_storage_path / f"{record.id}.enc"
        enc_file.write_bytes(enc_bytes)
        record.encrypted_audio_path = f"{record.id}.enc"
        record.retention_expires_at = datetime.now(timezone.utc) + timedelta(days=retention_days)

    meta = AudioFileMetadata(
        detection_id=record.id,
        mime_type=ai_out.preprocessed.mime_type,
        detected_container=ai_out.preprocessed.detected_container,
        file_size_bytes=ai_out.preprocessed.file_size_bytes,
        sample_rate=ai_out.preprocessed.sample_rate,
        channels=ai_out.preprocessed.original_channels,
        codec_info=ai_out.preprocessed.codec_info,
        snr_db=ai_out.preprocessed.snr_db,
        rms_energy=ai_out.preprocessed.rms_energy,
        preprocessing_summary=ai_out.preprocessed.preprocessing_summary,
    )
    db.add(meta)

    is_suspicious = ai_out.classification == "POTENTIALLY_AI_GENERATED"
    fp = AudioFingerprint(
        detection_id=record.id,
        sha256_hash=ai_out.preprocessed.sha256_hash,
        perceptual_hash=ai_out.perceptual_hash,
        embedding_vector_json=ai_out.embedding_vector,
        is_suspicious=is_suspicious,
        first_seen_at=match_info.first_seen_at or datetime.now(timezone.utc),
        last_seen_at=datetime.now(timezone.utc),
        seen_count=match_info.seen_count if match_info.matched else 1,
    )
    db.add(fp)

    report = DetectionReport(
        detection_id=record.id,
        summary_explanation=ai_out.summary_explanation,
        recommended_action=ai_out.recommended_action,
        feature_metrics_json=ai_out.feature_metrics,
        waveform_json=ai_out.visualizations["waveform"],
        spectrogram_json=ai_out.visualizations["spectrogram"],
        mfcc_json=ai_out.visualizations["mfcc"],
        frequency_spectrum_json=ai_out.visualizations["frequency_spectrum"],
    )
    db.add(report)

    # Create automated security alert for high-risk detections or known suspicious matches
    auto_alert = prefs.auto_alert_high_risk if prefs else True
    if auto_alert and is_suspicious:
        db.add(
            SecurityAlert(
                user_id=user.id,
                detection_id=record.id,
                severity="CRITICAL" if ai_out.confidence_score >= 0.85 else "HIGH",
                alert_type="AI_CLONE_SUSPECTED",
                title=f"Potentially AI-Generated Voice Detected ({safe_name})",
                description=ai_out.summary_explanation,
                recommended_verification=ai_out.recommended_action,
                status="OPEN",
            )
        )
    if match_info.matched:
        db.add(
            SecurityAlert(
                user_id=user.id,
                detection_id=record.id,
                severity="HIGH",
                alert_type="DUPLICATE_SUSPICIOUS_AUDIO" if match_info.match_type == "EXACT_SHA256" else "SIMILAR_SUSPICIOUS_AUDIO",
                title=f"Previously Encountered Recording Match ({safe_name})",
                description=match_info.warning_message or "Matched a previously analyzed recording.",
                recommended_verification="Confirm caller identity via an independent trusted callback number.",
                status="OPEN",
            )
        )

    db.commit()
    db.refresh(record)
    db.refresh(meta)
    db.refresh(fp)
    db.refresh(report)

    log_audit_event(
        db,
        action="DETECTION_COMPLETED",
        resource_type="detection",
        actor_user_id=user.id,
        resource_id=record.id,
        request=request,
        details={
            "classification": record.classification,
            "confidence": record.confidence_score,
            "model_version": active_model.version,
            "retained": record.is_retained,
            "matched": match_info.matched,
        },
    )

    return DetectionDetailOut(
        id=record.id,
        user_id=record.user_id,
        original_filename=record.original_filename,
        classification=record.classification,
        confidence_score=record.confidence_score,
        raw_ai_probability=record.raw_ai_probability,
        analysis_status=record.analysis_status,
        duration_seconds=record.duration_seconds,
        is_retained=record.is_retained,
        retention_expires_at=record.retention_expires_at,
        is_duplicate_match=record.is_duplicate_match,
        matched_record_id=record.matched_record_id,
        model_version=active_model.version,
        is_validated_production=active_model.is_validated_production,
        created_at=record.created_at,
        audio_metadata=AudioMetadataOut.model_validate(meta),
        fingerprint=FingerprintOut.model_validate(fp),
        report=DetectionReportOut.model_validate(report),
        match_warning=match_info,
    )
