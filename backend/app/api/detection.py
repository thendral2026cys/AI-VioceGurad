"""Audio upload, real AI detection, detail retrieval, and encrypted audio playback endpoints."""

from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.tables import DetectionRecord, User
from app.schemas.detection import (
    AudioMetadataOut,
    DetectionDetailOut,
    DetectionReportOut,
    FingerprintOut,
    MatchWarningOut,
)
from app.security.auth_utils import decrypt_bytes, get_current_user
from app.security.middleware import limiter
from app.services.detection_service import process_audio_upload

router = APIRouter(prefix="/api/detection", tags=["AI Voice Detection"])


@router.post("/upload", response_model=DetectionDetailOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
async def upload_and_detect(
    request: Request,
    file: UploadFile = File(...),
    retain_audio: Optional[bool] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    chunks = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > settings.MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Upload exceeds maximum limit of {settings.MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
            )
        chunks.append(chunk)
    raw_bytes = b"".join(chunks)

    return process_audio_upload(
        db,
        user=current_user,
        filename=file.filename or "recording.wav",
        raw_bytes=raw_bytes,
        retain_audio_requested=retain_audio,
        request=request,
    )


@router.get("/{detection_id}", response_model=DetectionDetailOut)
def get_detection_detail(
    detection_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = (
        db.query(DetectionRecord)
        .filter(DetectionRecord.id == detection_id, DetectionRecord.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Detection record not found.")

    match_warning = MatchWarningOut(
        matched=record.is_duplicate_match,
        matched_record_id=record.matched_record_id,
        first_seen_at=record.fingerprint.first_seen_at if record.fingerprint else None,
        last_seen_at=record.fingerprint.last_seen_at if record.fingerprint else None,
        seen_count=record.fingerprint.seen_count if record.fingerprint else 1,
        warning_message=(
            "This recording matched a previously analyzed recording in threat intelligence."
            if record.is_duplicate_match
            else None
        ),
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
        model_version=record.model_version.version if record.model_version else "unknown",
        is_validated_production=record.model_version.is_validated_production if record.model_version else False,
        created_at=record.created_at,
        audio_metadata=AudioMetadataOut.model_validate(record.audio_metadata) if record.audio_metadata else None,
        fingerprint=FingerprintOut.model_validate(record.fingerprint) if record.fingerprint else None,
        report=DetectionReportOut.model_validate(record.report) if record.report else None,
        match_warning=match_warning,
    )


@router.get("/{detection_id}/audio")
def stream_retained_audio(
    detection_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = (
        db.query(DetectionRecord)
        .filter(DetectionRecord.id == detection_id, DetectionRecord.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Detection record not found.")
    if not record.is_retained or not record.encrypted_audio_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audio recording was not retained under current privacy consent.",
        )
    if record.retention_expires_at:
        exp = record.retention_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < datetime.now(timezone.utc):
            raise HTTPException(status_code=status.HTTP_410_GONE, detail="Retained audio has expired.")

    settings = get_settings()
    enc_file = (settings.audio_storage_path / record.encrypted_audio_path).resolve()
    if not str(enc_file).startswith(str(settings.audio_storage_path.resolve())) or not enc_file.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Encrypted audio file is unavailable.")

    raw_bytes = decrypt_bytes(enc_file.read_bytes())
    mime = record.audio_metadata.mime_type if record.audio_metadata else "audio/wav"
    return Response(content=raw_bytes, media_type=mime)
