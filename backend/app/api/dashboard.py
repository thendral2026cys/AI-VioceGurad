"""Main Security Dashboard statistics computed strictly from real database records."""

import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.history import _to_summary
from app.core.config import get_settings
from app.database.session import get_db
from app.models.tables import DetectionRecord, ModelVersion, SecurityAlert, User
from app.schemas.detection import DashboardStatsResponse, ModelVersionOut, SecurityAlertOut, TrendPoint
from app.security.auth_utils import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["Security Dashboard"])


@router.get("/statistics", response_model=DashboardStatsResponse)
def get_dashboard_statistics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_records = (
        db.query(DetectionRecord)
        .filter(DetectionRecord.user_id == current_user.id)
        .order_by(desc(DetectionRecord.created_at))
        .all()
    )

    total_analyzed = len(user_records)
    genuine_count = sum(1 for r in user_records if r.classification == "GENUINE")
    ai_generated_count = sum(1 for r in user_records if r.classification == "POTENTIALLY_AI_GENERATED")
    inconclusive_count = sum(1 for r in user_records if r.classification == "INCONCLUSIVE")
    duplicate_matches_count = sum(1 for r in user_records if r.is_duplicate_match)

    # Real 14-day time series from DB records
    today = datetime.now(timezone.utc).date()
    day_buckets = defaultdict(lambda: {"total": 0, "genuine": 0, "ai_generated": 0, "inconclusive": 0})
    for r in user_records:
        day_key = r.created_at.date().isoformat()
        day_buckets[day_key]["total"] += 1
        if r.classification == "GENUINE":
            day_buckets[day_key]["genuine"] += 1
        elif r.classification == "POTENTIALLY_AI_GENERATED":
            day_buckets[day_key]["ai_generated"] += 1
        else:
            day_buckets[day_key]["inconclusive"] += 1

    trends = []
    for offset in range(13, -1, -1):
        d = (today - timedelta(days=offset)).isoformat()
        b = day_buckets[d]
        trends.append(
            TrendPoint(
                date=d,
                total=b["total"],
                genuine=b["genuine"],
                ai_generated=b["ai_generated"],
                inconclusive=b["inconclusive"],
            )
        )

    recent_suspicious = [
        _to_summary(r) for r in user_records if r.classification == "POTENTIALLY_AI_GENERATED"
    ][:6]

    open_alerts_count = (
        db.query(SecurityAlert)
        .filter(SecurityAlert.user_id == current_user.id, SecurityAlert.status == "OPEN")
        .count()
    )
    recent_alerts = (
        db.query(SecurityAlert)
        .filter(SecurityAlert.user_id == current_user.id)
        .order_by(desc(SecurityAlert.created_at))
        .limit(6)
        .all()
    )

    active_model = db.query(ModelVersion).filter(ModelVersion.is_active.is_(True)).first()
    model_report_metrics = None
    if active_model:
        settings = get_settings()
        report_file = settings.model_path / f"model_report_{active_model.version}.json"
        if report_file.exists():
            try:
                model_report_metrics = json.loads(report_file.read_text(encoding="utf-8"))
            except Exception:
                model_report_metrics = None

    return DashboardStatsResponse(
        total_analyzed=total_analyzed,
        genuine_count=genuine_count,
        ai_generated_count=ai_generated_count,
        inconclusive_count=inconclusive_count,
        duplicate_matches_count=duplicate_matches_count,
        open_alerts_count=open_alerts_count,
        trends=trends,
        recent_suspicious=recent_suspicious,
        recent_alerts=[SecurityAlertOut.model_validate(a) for a in recent_alerts],
        active_model=ModelVersionOut.model_validate(active_model) if active_model else None,
        model_report_metrics=model_report_metrics,
    )
