"""Phase 1 tests: database schema, Argon2id hashing, auth endpoints, RBAC, encryption, audit logs."""

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.core.config import Settings, get_settings
from app.database.seed import seed_initial_records
from app.database.session import Base, _build_engine
from app.main import create_app
from app.models.tables import AuditLog, User
from app.security.auth_utils import decrypt_bytes, encrypt_bytes, hash_password, sanitize_filename, verify_password


@pytest.fixture()
def test_client(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "test_phase1.db"
    storage_dir = tmp_path / "storage"
    model_dir = tmp_path / "models"

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("JWT_SECRET_KEY", "unit-test-secret-key-at-least-32-chars-long")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "AdminPass!2026")
    get_settings.cache_clear()

    from app.database import session as db_session
    test_engine = _build_engine(f"sqlite:///{db_path.as_posix()}")
    db_session.engine = test_engine
    db_session.SessionLocal.configure(bind=test_engine)

    app = create_app()
    with TestClient(app) as client:
        yield client, test_engine, db_session.SessionLocal

    get_settings.cache_clear()


def test_database_tables_created(test_client):
    _client, test_engine, _SessionLocal = test_client
    inspector = inspect(test_engine)
    table_names = set(inspector.get_table_names())
    expected = {
        "users",
        "user_preferences",
        "system_policies",
        "model_versions",
        "detection_records",
        "audio_file_metadata",
        "audio_fingerprints",
        "detection_reports",
        "security_alerts",
        "audit_logs",
        "revoked_tokens",
    }
    assert expected.issubset(table_names)


def test_argon2id_hashing_and_encryption():
    pw = "SecureVoice!99"
    hashed = hash_password(pw)
    assert hashed.startswith("$argon2id$")
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPass!99", hashed) is False

    sample = b"binary-audio-bytes-test"
    encrypted = encrypt_bytes(sample)
    assert encrypted != sample
    assert decrypt_bytes(encrypted) == sample

    assert ".." not in sanitize_filename("../../etc/passwd.wav")


def test_register_login_logout_and_preferences(test_client):
    client, _eng, SessionLocal = test_client

    # Health check & security headers
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.headers.get("x-content-type-options") == "nosniff"
    assert h.headers.get("x-frame-options") == "DENY"

    # Weak password rejected
    bad_reg = client.post(
        "/api/auth/register",
        json={
            "email": "weak@example.com",
            "username": "weakuser",
            "full_name": "Weak User",
            "password": "weak",
        },
    )
    assert bad_reg.status_code in (400, 422)

    # Valid registration
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "analyst@example.com",
            "username": "analyst1",
            "full_name": "Security Analyst",
            "password": "StrongPassword!123",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["role"] == "user"
    assert "password_hash" not in data["user"]
    token = data["access_token"]

    # Authenticated /me
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "analyst1"

    # Update preferences
    pref = client.put(
        "/api/auth/preferences",
        headers={"Authorization": f"Bearer {token}"},
        json={"retain_audio_consent": True, "retention_days": 14},
    )
    assert pref.status_code == 200
    assert pref.json()["retain_audio_consent"] is True
    assert pref.json()["retention_days"] == 14

    # Logout revokes token
    out = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert out.status_code == 200
    me_after = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_after.status_code == 401

    # Login with username or email works and writes audit log
    login = client.post(
        "/api/auth/login",
        json={"identifier": "analyst@example.com", "password": "StrongPassword!123"},
    )
    assert login.status_code == 200

    with SessionLocal() as db:
        logs = db.query(AuditLog).all()
        actions = {l.action for l in logs}
        assert "USER_REGISTERED" in actions
        assert "USER_LOGIN" in actions
        assert "USER_LOGOUT" in actions
        for log in logs:
            assert "StrongPassword!123" not in str(log.details_json)
