"""Authentication, session management, and user preference endpoints."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.tables import RevokedToken, SystemPolicy, User, UserPreference
from app.schemas.auth import (
    LoginRequest,
    PreferencesOut,
    PreferencesUpdate,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.security.auth_utils import (
    create_access_token,
    decode_access_token,
    extract_token_from_request,
    get_current_user,
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.security.middleware import limiter
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def register(payload: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    pw_err = validate_password_strength(payload.password)
    if pw_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pw_err)

    normalized_email = payload.email.strip().lower()
    normalized_username = payload.username.strip()

    existing = (
        db.query(User)
        .filter(or_(User.email == normalized_email, User.username == normalized_username))
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email or username already exists.",
        )

    settings = get_settings()
    user = User(
        email=normalized_email,
        username=normalized_username,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="user",
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    policy = db.query(SystemPolicy).first()
    default_days = policy.default_retention_days if policy else settings.DEFAULT_RETENTION_DAYS

    prefs = UserPreference(
        user_id=user.id,
        retain_audio_consent=False,
        retention_days=default_days,
        auto_alert_high_risk=True,
        share_anonymized_hashes=True,
    )
    db.add(prefs)
    db.commit()
    db.refresh(user)

    token, _jti, expires_at = create_access_token(user.id, user.role)
    response.set_cookie(
        key="vg_access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=(settings.APP_ENV == "production"),
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )

    log_audit_event(
        db,
        action="USER_REGISTERED",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        request=request,
        details={"role": user.role},
    )

    return TokenResponse(access_token=token, expires_at=expires_at, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
@limiter.limit("15/minute")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ident = payload.identifier.strip()
    user = (
        db.query(User)
        .filter(or_(User.email == ident.lower(), User.username == ident))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        log_audit_event(
            db,
            action="USER_LOGIN_FAILED",
            resource_type="auth",
            status="FAILURE",
            request=request,
            details={"identifier": ident},
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    if not user.is_active:
        log_audit_event(
            db,
            action="USER_LOGIN_BLOCKED",
            resource_type="auth",
            actor_user_id=user.id,
            status="DENIED",
            request=request,
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account has been disabled by administrator.")

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    settings = get_settings()
    token, _jti, expires_at = create_access_token(user.id, user.role)
    response.set_cookie(
        key="vg_access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=(settings.APP_ENV == "production"),
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )

    log_audit_event(
        db,
        action="USER_LOGIN",
        resource_type="auth",
        actor_user_id=user.id,
        resource_id=user.id,
        request=request,
    )

    return TokenResponse(access_token=token, expires_at=expires_at, user=UserOut.model_validate(user))


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    token: str = Depends(extract_token_from_request),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payload = decode_access_token(token)
    jti = payload["jti"]
    exp_ts = payload["exp"]
    if not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        db.add(
            RevokedToken(
                jti=jti,
                expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc),
            )
        )
        db.commit()

    response.delete_cookie("vg_access_token")
    log_audit_event(
        db,
        action="USER_LOGOUT",
        resource_type="auth",
        actor_user_id=current_user.id,
        resource_id=current_user.id,
        request=request,
    )
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.get("/preferences", response_model=PreferencesOut)
def get_preferences(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = db.query(UserPreference).filter(UserPreference.user_id == current_user.id).first()
    if not prefs:
        prefs = UserPreference(user_id=current_user.id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return PreferencesOut.model_validate(prefs)


@router.put("/preferences", response_model=PreferencesOut)
def update_preferences(
    payload: PreferencesUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = db.query(UserPreference).filter(UserPreference.user_id == current_user.id).first()
    if not prefs:
        prefs = UserPreference(user_id=current_user.id)
        db.add(prefs)

    policy = db.query(SystemPolicy).first()
    max_days = policy.max_retention_days if policy else 90

    if payload.retain_audio_consent is not None:
        if policy and not policy.allow_user_audio_retention and payload.retain_audio_consent:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="System policy currently disallows server-side audio retention.",
            )
        prefs.retain_audio_consent = payload.retain_audio_consent
    if payload.retention_days is not None:
        prefs.retention_days = min(payload.retention_days, max_days)
    if payload.auto_alert_high_risk is not None:
        prefs.auto_alert_high_risk = payload.auto_alert_high_risk
    if payload.share_anonymized_hashes is not None:
        prefs.share_anonymized_hashes = payload.share_anonymized_hashes

    db.commit()
    db.refresh(prefs)

    log_audit_event(
        db,
        action="PREFERENCES_UPDATED",
        resource_type="user_preferences",
        actor_user_id=current_user.id,
        resource_id=prefs.id,
        request=request,
        details={"retain_audio_consent": prefs.retain_audio_consent, "retention_days": prefs.retention_days},
    )
    return PreferencesOut.model_validate(prefs)
