"""Pydantic schemas for authentication and user privacy preferences."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_\-]+$")
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=2, max_length=255, description="Email or username")
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: str
    email: str
    username: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut


class PreferencesOut(BaseModel):
    retain_audio_consent: bool
    retention_days: int
    auto_alert_high_risk: bool
    share_anonymized_hashes: bool
    updated_at: datetime

    model_config = {"from_attributes": True}


class PreferencesUpdate(BaseModel):
    retain_audio_consent: Optional[bool] = None
    retention_days: Optional[int] = Field(default=None, ge=1, le=365)
    auto_alert_high_risk: Optional[bool] = None
    share_anonymized_hashes: Optional[bool] = None
