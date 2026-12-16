"""Searchable, paginated detection history and report export endpoints (strictly user-isolated)."""

import csv
import io
import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.tables import DetectionRecord, User
from app.schemas.detection import DetectionDetailOut, DetectionSummaryOut, HistoryListResponse
from app.security.auth_utils import get_current_user
from app.services.audit_service import log_audit_event

router = APIRouter(tags=["Detection History & Reports"])


def _safe_csv_cell(val: object) -> str:
    s = str(val if val is not None else "")
    if s.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + s
    return s


def _to_summary(rec: DetectionRecord) -> DetectionSummaryOut:
    return DetectionSummaryOut(
        id=rec.id,
        user_id=rec.user_id,
        original_filename=rec.original_filename,
        classification=rec.classification,
        confidence_score=rec.confidence_score,
        raw_ai_probability=rec.raw_ai_probability,
        analysis_status=rec.analysis_status,
        duration_seconds=rec.duration_seconds,
        is_retained=rec.is_retained,
        retention_expires_at=rec.retention_expires_at,
        is_duplicate_match=rec.is_duplicate_match,
        matched_record_id=rec.matched_record_id,
        model_version=rec.model_version.version if rec.model_version else "unknown",
        is_validated_production=rec.model_version.is_validated_production if rec.model_version else False,
        created_at=rec.created_at,
    )


@router.get("/api/history", response_model=HistoryListResponse)
def list_detection_history(
    search: Optional[str] = Query(default=None, max_length=120),
    classification: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    sort_by: str = Query(default="created_at", pattern=r"^(created_at|confidence_score|duration_seconds|original_filename)$"),
    sort_dir: str = Query(default="desc", pattern=r"^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(DetectionRecord).filter(DetectionRecord.user_id == current_user.id)

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(DetectionRecord.original_filename.ilike(term))
    if classification and classification in {"GENUINE", "POTENTIALLY_AI_GENERATED", "INCONCLUSIVE"}:
        query = query.filter(DetectionRecord.classification == classification)
    if date_from:
        query = query.filter(DetectionRecord.created_at >= date_from)
    if date_to:
        query = query.filter(DetectionRecord.created_at <= date_to)

    total = query.count()
    sort_col = getattr(DetectionRecord, sort_by)
    order_fn = desc if sort_dir == "desc" else asc
    rows = query.order_by(order_fn(sort_col)).offset((page - 1) * page_size).limit(page_size).all()

    total_pages = max(1, (total + page_size - 1) // page_size)
    return HistoryListResponse(
        items=[_to_summary(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.delete("/api/history/{detection_id}")
def delete_detection_record(
    detection_id: str,
    request: Request,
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

    if record.encrypted_audio_path:
        settings = get_settings()
        enc_file = (settings.audio_storage_path / record.encrypted_audio_path).resolve()
        if str(enc_file).startswith(str(settings.audio_storage_path.resolve())) and enc_file.exists():
            enc_file.unlink(missing_ok=True)

    filename = record.original_filename
    db.delete(record)
    db.commit()

    log_audit_event(
        db,
        action="DETECTION_DELETED",
        resource_type="detection",
        actor_user_id=current_user.id,
        resource_id=detection_id,
        request=request,
        details={"original_filename": filename},
    )
    return {"message": "Detection record and associated data deleted."}


@router.get("/api/reports/{detection_id}", response_model=DetectionDetailOut)
def get_report(
    detection_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.api.detection import get_detection_detail
    return get_detection_detail(detection_id=detection_id, current_user=current_user, db=db)


@router.get("/api/reports/{detection_id}/export")
def export_report(
    detection_id: str,
    format: str = Query(default="json", pattern=r"^(json|csv)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = (
        db.query(DetectionRecord)
        .filter(DetectionRecord.id == detection_id, DetectionRecord.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Detection report not found.")

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "detection_id",
            "original_filename",
            "classification",
            "confidence_score",
            "raw_ai_probability",
            "analysis_status",
            "duration_seconds",
            "model_version",
            "sha256_hash",
            "perceptual_hash",
            "created_at",
            "summary_explanation",
            "recommended_action",
        ])
        writer.writerow([
            _safe_csv_cell(record.id),
            _safe_csv_cell(record.original_filename),
            _safe_csv_cell(record.classification),
            _safe_csv_cell(record.confidence_score),
            _safe_csv_cell(record.raw_ai_probability),
            _safe_csv_cell(record.analysis_status),
            _safe_csv_cell(record.duration_seconds),
            _safe_csv_cell(record.model_version.version if record.model_version else "unknown"),
            _safe_csv_cell(record.fingerprint.sha256_hash if record.fingerprint else ""),
            _safe_csv_cell(record.fingerprint.perceptual_hash if record.fingerprint else ""),
            _safe_csv_cell(record.created_at.isoformat()),
            _safe_csv_cell(record.report.summary_explanation if record.report else ""),
            _safe_csv_cell(record.report.recommended_action if record.report else ""),
        ])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="voiceguard_report_{record.id[:8]}.csv"'},
        )

    payload = {
        "detection_id": record.id,
        "original_filename": record.original_filename,
        "classification": record.classification,
        "confidence_score": record.confidence_score,
        "raw_ai_probability": record.raw_ai_probability,
        "analysis_status": record.analysis_status,
        "duration_seconds": record.duration_seconds,
        "model_version": record.model_version.version if record.model_version else "unknown",
        "is_validated_production": record.model_version.is_validated_production if record.model_version else False,
        "created_at": record.created_at.isoformat(),
        "audio_metadata": {
            "mime_type": record.audio_metadata.mime_type,
            "detected_container": record.audio_metadata.detected_container,
            "file_size_bytes": record.audio_metadata.file_size_bytes,
            "sample_rate": record.audio_metadata.sample_rate,
            "channels": record.audio_metadata.channels,
            "snr_db": record.audio_metadata.snr_db,
            "rms_energy": record.audio_metadata.rms_energy,
        } if record.audio_metadata else None,
        "fingerprint": {
            "sha256_hash": record.fingerprint.sha256_hash,
            "perceptual_hash": record.fingerprint.perceptual_hash,
            "first_seen_at": record.fingerprint.first_seen_at.isoformat(),
            "last_seen_at": record.fingerprint.last_seen_at.isoformat(),
            "seen_count": record.fingerprint.seen_count,
        } if record.fingerprint else None,
        "report": {
            "summary_explanation": record.report.summary_explanation,
            "recommended_action": record.report.recommended_action,
            "feature_metrics": record.report.feature_metrics_json,
        } if record.report else None,
    }
    return Response(
        content=json.dumps(payload, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="voiceguard_report_{record.id[:8]}.json"'},
    )
