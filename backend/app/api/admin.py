"""Protected Admin Dashboard endpoints with strict RBAC and user-privacy boundaries."""

import platform
from typing import List, Optional

import torch
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.tables import (
    AuditLog,
    DetectionRecord,
    ModelVersion,
    SecurityAlert,
    SystemPolicy,
    User,
)
from app.schemas.detection import (
    AdminUserOut,
    AdminUserUpdate,
    AuditLogOut,
    ModelVersionOut,
    SecurityAlertOut,
    SystemPolicyOut,
    SystemPolicyUpdate,
)
from app.security.auth_utils import require_admin
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/admin", tags=["Admin Dashboard"])


@router.get("/overview")
def get_admin_overview(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.is_active.is_(True)).count()
    total_detections = db.query(DetectionRecord).count()
    ai_detections = db.query(DetectionRecord).filter(DetectionRecord.classification == "POTENTIALLY_AI_GENERATED").count()
    genuine_detections = db.query(DetectionRecord).filter(DetectionRecord.classification == "GENUINE").count()
    inconclusive_detections = db.query(DetectionRecord).filter(DetectionRecord.classification == "INCONCLUSIVE").count()
    open_incidents = db.query(SecurityAlert).filter(SecurityAlert.status == "OPEN").count()
    retained_audio_count = db.query(DetectionRecord).filter(DetectionRecord.is_retained.is_(True)).count()
    active_model = db.query(ModelVersion).filter(ModelVersion.is_active.is_(True)).first()

    return {
        "total_users": total_users,
        "active_users": active_users,
        "total_detections": total_detections,
        "ai_detections": ai_detections,
        "genuine_detections": genuine_detections,
        "inconclusive_detections": inconclusive_detections,
        "open_incidents": open_incidents,
        "retained_audio_count": retained_audio_count,
        "active_model": ModelVersionOut.model_validate(active_model) if active_model else None,
        "privacy_notice": (
            "Administrator view provides aggregate telemetry and incident metadata only. "
            "Private user audio recordings are encrypted per-user and inaccessible without explicit authorization."
        ),
    }


@router.get("/health")
def get_system_health(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    db_ok = True
    try:
        db.execute(func.count(User.id))
    except Exception:
        db_ok = False

    active_model = db.query(ModelVersion).filter(ModelVersion.is_active.is_(True)).first()
    model_weights_ready = False
    if active_model and active_model.weights_path:
        from pathlib import Path
        p = Path(active_model.weights_path)
        if not p.is_absolute():
            p = settings.model_path / p.name
        model_weights_ready = p.exists()

    return {
        "database_status": "healthy" if db_ok else "degraded",
        "model_weights_ready": model_weights_ready,
        "active_model_version": active_model.version if active_model else None,
        "pytorch_version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "inference_device": "cuda" if torch.cuda.is_available() else "cpu",
        "python_version": platform.python_version(),
        "app_env": settings.APP_ENV,
    }


@router.get("/users", response_model=List[AdminUserOut])
def list_users(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(desc(User.created_at)).all()
    counts = dict(
        db.query(DetectionRecord.user_id, func.count(DetectionRecord.id))
        .group_by(DetectionRecord.user_id)
        .all()
    )
    return [
        AdminUserOut(
            id=u.id,
            email=u.email,
            username=u.username,
            full_name=u.full_name,
            role=u.role,
            is_active=u.is_active,
            created_at=u.created_at,
            last_login_at=u.last_login_at,
            detection_count=int(counts.get(u.id, 0)),
        )
        for u in users
    ]


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user_access(
    user_id: str,
    payload: AdminUserUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if target.id == admin.id and ((payload.role and payload.role != "admin") or (payload.is_active is False)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate or demote their own active session.",
        )

    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    db.commit()
    db.refresh(target)

    log_audit_event(
        db,
        action="ADMIN_USER_UPDATED",
        resource_type="user",
        actor_user_id=admin.id,
        resource_id=target.id,
        request=request,
        details={"role": target.role, "is_active": target.is_active},
    )
    det_count = db.query(DetectionRecord).filter(DetectionRecord.user_id == target.id).count()
    return AdminUserOut(
        id=target.id,
        email=target.email,
        username=target.username,
        full_name=target.full_name,
        role=target.role,
        is_active=target.is_active,
        created_at=target.created_at,
        last_login_at=target.last_login_at,
        detection_count=det_count,
    )


@router.get("/incidents", response_model=List[SecurityAlertOut])
def list_system_incidents(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    alerts = (
        db.query(SecurityAlert)
        .order_by(desc(SecurityAlert.created_at))
        .limit(100)
        .all()
    )
    return [SecurityAlertOut.model_validate(a) for a in alerts]


@router.get("/audit-logs", response_model=List[AuditLogOut])
def get_audit_logs(
    action: Optional[str] = Query(default=None, max_length=80),
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.ilike(f"%{action.strip()}%"))
    logs = q.order_by(desc(AuditLog.created_at)).limit(limit).all()
    return [AuditLogOut.model_validate(l) for l in logs]


@router.get("/models", response_model=List[ModelVersionOut])
def list_model_versions(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    models = db.query(ModelVersion).order_by(desc(ModelVersion.created_at)).all()
    return [ModelVersionOut.model_validate(m) for m in models]


@router.post("/models/{model_id}/activate", response_model=ModelVersionOut)
def activate_model_version(
    model_id: str,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model version not found.")

    db.query(ModelVersion).update({ModelVersion.is_active: False})
    target.is_active = True
    db.commit()
    db.refresh(target)

    log_audit_event(
        db,
        action="ADMIN_MODEL_ACTIVATED",
        resource_type="model_version",
        actor_user_id=admin.id,
        resource_id=target.id,
        request=request,
        details={"version": target.version},
    )
    return ModelVersionOut.model_validate(target)


@router.get("/retention-policy", response_model=SystemPolicyOut)
def get_retention_policy(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    policy = db.query(SystemPolicy).first()
    if not policy:
        policy = SystemPolicy()
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return SystemPolicyOut.model_validate(policy)


@router.put("/retention-policy", response_model=SystemPolicyOut)
def update_retention_policy(
    payload: SystemPolicyUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    policy = db.query(SystemPolicy).first()
    if not policy:
        policy = SystemPolicy()
        db.add(policy)

    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(policy, field, val)
    db.commit()
    db.refresh(policy)

    log_audit_event(
        db,
        action="ADMIN_POLICY_UPDATED",
        resource_type="system_policy",
        actor_user_id=admin.id,
        resource_id=policy.id,
        request=request,
        details=payload.model_dump(exclude_none=True),
    )
    return SystemPolicyOut.model_validate(policy)
