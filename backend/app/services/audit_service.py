"""Sanitized security audit logging service."""

from typing import Any, Dict, Optional
from fastapi import Request
from sqlalchemy.orm import Session

from app.models.tables import AuditLog

_SENSITIVE_KEYS = {"password", "password_hash", "token", "access_token", "secret", "authorization", "key", "jwt"}


def _sanitize_details(details: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not details:
        return {}
    clean: Dict[str, Any] = {}
    for k, v in details.items():
        if any(s in str(k).lower() for s in _SENSITIVE_KEYS):
            clean[k] = "[REDACTED]"
        elif isinstance(v, dict):
            clean[k] = _sanitize_details(v)
        else:
            clean[k] = v
    return clean


def log_audit_event(
    db: Session,
    *,
    action: str,
    resource_type: str,
    status: str = "SUCCESS",
    actor_user_id: Optional[str] = None,
    resource_id: Optional[str] = None,
    request: Optional[Request] = None,
    details: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    ip_address = None
    user_agent = None
    if request is not None:
        ip_address = request.client.host if request.client else None
        user_agent = (request.headers.get("user-agent") or "")[:250]

    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action[:80],
        resource_type=resource_type[:60],
        resource_id=resource_id[:64] if resource_id else None,
        ip_address=ip_address,
        user_agent=user_agent,
        status=status,
        details_json=_sanitize_details(details),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
