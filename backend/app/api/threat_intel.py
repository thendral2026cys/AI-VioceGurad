"""Threat Intelligence & Known Suspicious Recording Detection endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.tables import AudioFingerprint, DetectionRecord, User, UserPreference
from app.schemas.detection import (
    HashCheckRequest,
    HashCheckResponse,
    ThreatIntelResponse,
    ThreatMatchOut,
)
from app.security.auth_utils import get_current_user

router = APIRouter(prefix="/api/threat-intel", tags=["Threat Intelligence"])

TECHNICAL_DISCLAIMER = (
    "Cryptographic SHA-256 hashes only identify byte-identical files. Acoustic perceptual fingerprints "
    "may detect similar audio across re-encodings, but do NOT prove speaker identity or establish fraud by themselves."
)


@router.get("/matches", response_model=ThreatIntelResponse)
def get_known_recording_intel(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(DetectionRecord, AudioFingerprint)
        .join(AudioFingerprint, AudioFingerprint.detection_id == DetectionRecord.id)
        .filter(DetectionRecord.user_id == current_user.id)
        .order_by(desc(AudioFingerprint.last_seen_at))
        .limit(50)
        .all()
    )

    records = [
        ThreatMatchOut(
            detection_id=rec.id,
            original_filename=rec.original_filename,
            classification=rec.classification,
            confidence_score=rec.confidence_score,
            sha256_hash=fp.sha256_hash,
            perceptual_hash=fp.perceptual_hash,
            is_suspicious=fp.is_suspicious,
            is_duplicate_match=rec.is_duplicate_match,
            matched_record_id=rec.matched_record_id,
            first_seen_at=fp.first_seen_at,
            last_seen_at=fp.last_seen_at,
            seen_count=fp.seen_count,
            created_at=rec.created_at,
        )
        for rec, fp in rows
    ]

    tracked_suspicious = sum(1 for r in records if r.is_suspicious)
    dup_events = sum(1 for r in records if r.is_duplicate_match or r.seen_count > 1)

    return ThreatIntelResponse(
        tracked_suspicious_count=tracked_suspicious,
        duplicate_match_events=dup_events,
        records=records,
        technical_disclaimer=TECHNICAL_DISCLAIMER,
    )


@router.post("/check-hash", response_model=HashCheckResponse)
def check_sha256_hash(
    payload: HashCheckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_hash = payload.sha256_hash.lower()
    matches = (
        db.query(AudioFingerprint, DetectionRecord, UserPreference)
        .join(DetectionRecord, AudioFingerprint.detection_id == DetectionRecord.id)
        .outerjoin(UserPreference, UserPreference.user_id == DetectionRecord.user_id)
        .filter(
            AudioFingerprint.sha256_hash == target_hash,
            or_(
                DetectionRecord.user_id == current_user.id,
                (AudioFingerprint.is_suspicious.is_(True)) & (UserPreference.share_anonymized_hashes.is_(True)),
            ),
        )
        .order_by(AudioFingerprint.first_seen_at.asc())
        .all()
    )

    if not matches:
        return HashCheckResponse(
            found=False,
            match_count=0,
            is_suspicious=False,
            message="No matching SHA-256 recording hash found in accessible threat intelligence.",
        )

    is_suspicious = any(fp.is_suspicious for fp, _r, _p in matches)
    first_seen = matches[0][0].first_seen_at
    last_seen = max(fp.last_seen_at for fp, _r, _p in matches)
    seen_total = max(fp.seen_count for fp, _r, _p in matches)

    return HashCheckResponse(
        found=True,
        match_count=seen_total,
        is_suspicious=is_suspicious,
        first_seen_at=first_seen,
        last_seen_at=last_seen,
        message=(
            "Exact SHA-256 match found against previously flagged suspicious file(s). Perform independent callback verification."
            if is_suspicious
            else "Exact SHA-256 match found in your previously analyzed recordings (not flagged suspicious)."
        ),
    )
