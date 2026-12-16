"""Security & Prevention Centre endpoints: alerts, incident reporting, and verification playbooks."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.tables import DetectionRecord, SecurityAlert, User
from app.schemas.detection import AlertUpdate, IncidentReportCreate, SecurityAlertOut
from app.security.auth_utils import get_current_user
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/prevention", tags=["Security & Prevention"])


@router.get("/alerts", response_model=List[SecurityAlertOut])
def list_alerts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alerts = (
        db.query(SecurityAlert)
        .filter(SecurityAlert.user_id == current_user.id)
        .order_by(desc(SecurityAlert.created_at))
        .limit(100)
        .all()
    )
    return [SecurityAlertOut.model_validate(a) for a in alerts]


@router.post("/incidents", response_model=SecurityAlertOut, status_code=status.HTTP_201_CREATED)
def submit_incident_report(
    payload: IncidentReportCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    detection_id = None
    if payload.detection_id:
        rec = (
            db.query(DetectionRecord)
            .filter(DetectionRecord.id == payload.detection_id, DetectionRecord.user_id == current_user.id)
            .first()
        )
        if not rec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced detection record not found.")
        detection_id = rec.id

    ctx = f" [Context: {payload.impersonated_context}]" if payload.impersonated_context else ""
    alert = SecurityAlert(
        user_id=current_user.id,
        detection_id=detection_id,
        severity=payload.severity,
        alert_type="INCIDENT_REPORT",
        title=f"{payload.title}{ctx}"[:180],
        description=payload.description,
        recommended_verification=(
            "1. Pause any financial, credential, or urgent authorization request. "
            "2. Contact the purported sender via a previously verified phone number or in-person. "
            "3. Preserve call logs and avoid relying solely on an AI detection score as accusation proof."
        ),
        status="OPEN",
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)

    log_audit_event(
        db,
        action="INCIDENT_REPORTED",
        resource_type="security_alert",
        actor_user_id=current_user.id,
        resource_id=alert.id,
        request=request,
        details={"severity": alert.severity, "detection_id": detection_id},
    )
    return SecurityAlertOut.model_validate(alert)


@router.patch("/alerts/{alert_id}", response_model=SecurityAlertOut)
def update_alert_status(
    alert_id: str,
    payload: AlertUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alert = (
        db.query(SecurityAlert)
        .filter(SecurityAlert.id == alert_id, SecurityAlert.user_id == current_user.id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Security alert not found.")

    alert.status = payload.status
    if payload.reporter_notes is not None:
        alert.reporter_notes = payload.reporter_notes
    db.commit()
    db.refresh(alert)

    log_audit_event(
        db,
        action="ALERT_UPDATED",
        resource_type="security_alert",
        actor_user_id=current_user.id,
        resource_id=alert.id,
        request=request,
        details={"status": alert.status},
    )
    return SecurityAlertOut.model_validate(alert)


@router.get("/playbooks")
def get_verification_playbooks():
    return {
        "policy_notice": (
            "AI voice scores are probabilistic risk indicators—never use an automated score alone to accuse an "
            "individual of fraud. Always verify through an independent, trusted channel."
        ),
        "playbooks": [
            {
                "id": "family_emergency",
                "target": "Family Members & Close Contacts",
                "risk_scenario": "Urgent distress call requesting immediate UPI/wire transfer or OTP.",
                "steps": [
                    "Hang up politely and call the person back on their known saved contact number.",
                    "Ask a private family verification question that cannot be scraped from social media.",
                    "Confirm with a second family member before sending any money.",
                ],
            },
            {
                "id": "executive_finance",
                "target": "Company Managers & Executives",
                "risk_scenario": "Voicemail or call instructing bypass of standard vendor/payroll approval.",
                "steps": [
                    "Require dual-control sign-off via official corporate email or authenticated ticket system.",
                    "Never act on urgency/secrecy pressure alone over voice channels.",
                    "Log the call metadata and report to your internal Security Operations Center.",
                ],
            },
            {
                "id": "campus_staff",
                "target": "College Staff & Professors",
                "risk_scenario": "Voice message requesting confidential student records, grades, or fee transfers.",
                "steps": [
                    "Verify through the official university portal or institutional email domain.",
                    "Cross-check sender department extension against the official campus directory.",
                ],
            },
        ],
    }
