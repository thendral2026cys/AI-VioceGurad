"""Phase 3 tests: full API integration, isolation/IDOR, encrypted retention, duplicate matching, & admin RBAC."""

import io
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from ai_engine.train_baseline import _synthesize_natural_vocal_clip, _synthesize_vocoder_clone_clip
from app.core.config import get_settings
from app.database.session import _build_engine
from app.main import create_app


def _wav_bytes(samples: np.ndarray, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, samples, sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def _ogg_bytes(samples: np.ndarray, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, samples, sr, format="OGG", subtype="VORBIS")
    return buf.getvalue()


@pytest.fixture()
def api_env(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "test_phase3.db"
    storage_dir = tmp_path / "storage"
    model_dir = Path(__file__).resolve().parents[2] / "models"

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("JWT_SECRET_KEY", "phase3-unit-test-secret-key-32-chars-min")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    monkeypatch.setenv("BOOTSTRAP_ADMIN_EMAIL", "admin@test.local")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_USERNAME", "admin_soc")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "AdminTest!2026")
    get_settings.cache_clear()

    from app.database import session as db_session
    test_engine = _build_engine(f"sqlite:///{db_path.as_posix()}")
    db_session.engine = test_engine
    db_session.SessionLocal.configure(bind=test_engine)

    app = create_app()
    with TestClient(app) as client:
        yield client, storage_dir

    get_settings.cache_clear()


def _register_and_token(client: TestClient, email: str, username: str) -> str:
    res = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "username": username,
            "full_name": username,
            "password": "UserPass!2026",
        },
    )
    assert res.status_code == 201
    return res.json()["access_token"]


def test_full_detection_isolation_encryption_duplicates_and_admin(api_env):
    client, storage_dir = api_env

    token_a = _register_and_token(client, "alice@example.com", "alice_soc")
    token_b = _register_and_token(client, "bob@example.com", "bob_soc")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    rng = np.random.default_rng(1234)
    gen_audio = _synthesize_natural_vocal_clip(rng, speaker_f0=150.0, duration=3.0)
    syn_audio = _synthesize_vocoder_clone_clip(rng, speaker_f0=150.0, variant=1, duration=3.0)

    gen_wav = _wav_bytes(gen_audio)
    syn_wav = _wav_bytes(syn_audio)
    syn_ogg = _ogg_bytes(syn_audio)

    # 1. Malicious executable disguised as .wav must be rejected
    bad_up = client.post(
        "/api/detection/upload",
        headers=headers_a,
        files={"file": ("../../evil.wav", b"MZ\x90\x00" + b"\x00" * 100, "audio/wav")},
    )
    assert bad_up.status_code == 400
    assert "executable" in bad_up.json()["detail"].lower()

    # 2. Upload genuine audio WITHOUT retention consent
    up_gen = client.post(
        "/api/detection/upload",
        headers=headers_a,
        data={"retain_audio": "false"},
        files={"file": ("=cmd|genuine_call.wav", gen_wav, "audio/wav")},
    )
    assert up_gen.status_code == 201
    gen_data = up_gen.json()
    assert gen_data["classification"] == "GENUINE"
    assert gen_data["is_retained"] is False
    assert len(gen_data["report"]["waveform_json"]) > 10
    assert len(gen_data["report"]["spectrogram_json"]["matrix_db"]) == 40

    # Audio playback unavailable when not retained
    audio_404 = client.get(f"/api/detection/{gen_data['id']}/audio", headers=headers_a)
    assert audio_404.status_code == 404

    # 3. Upload synthetic audio WITH retention consent -> encrypted on disk
    up_syn = client.post(
        "/api/detection/upload",
        headers=headers_a,
        data={"retain_audio": "true"},
        files={"file": ("ceo_urgent_transfer.wav", syn_wav, "audio/wav")},
    )
    assert up_syn.status_code == 201
    syn_data = up_syn.json()
    assert syn_data["classification"] == "POTENTIALLY_AI_GENERATED"
    assert syn_data["is_retained"] is True

    enc_files = list((storage_dir / "audio").glob("*.enc"))
    assert len(enc_files) == 1
    assert not enc_files[0].read_bytes().startswith(b"RIFF")  # Must be encrypted, not raw WAV!

    stream_ok = client.get(f"/api/detection/{syn_data['id']}/audio", headers=headers_a)
    assert stream_ok.status_code == 200
    assert stream_ok.content == syn_wav

    # 4. IDOR / User Isolation: Bob cannot access, stream, export, or delete Alice's records
    assert client.get(f"/api/detection/{syn_data['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/detection/{syn_data['id']}/audio", headers=headers_b).status_code == 404
    assert client.get(f"/api/reports/{syn_data['id']}/export", headers=headers_b).status_code == 404
    assert client.delete(f"/api/history/{syn_data['id']}", headers=headers_b).status_code == 404

    # 5. Re-upload exact duplicate & transformed OGG -> duplicate / similarity warning triggered
    dup_up = client.post(
        "/api/detection/upload",
        headers=headers_a,
        files={"file": ("reupload_ceo.wav", syn_wav, "audio/wav")},
    )
    assert dup_up.status_code == 201
    assert dup_up.json()["match_warning"]["matched"] is True
    assert dup_up.json()["match_warning"]["match_type"] == "EXACT_SHA256"

    ogg_up = client.post(
        "/api/detection/upload",
        headers=headers_a,
        files={"file": ("reencoded_ceo.ogg", syn_ogg, "audio/ogg")},
    )
    assert ogg_up.status_code == 201
    assert ogg_up.json()["match_warning"]["matched"] is True

    # 6. Dashboard stats reflect real DB values
    dash = client.get("/api/dashboard/statistics", headers=headers_a)
    assert dash.status_code == 200
    d_json = dash.json()
    assert d_json["total_analyzed"] == 4
    assert d_json["genuine_count"] == 1
    assert d_json["ai_generated_count"] == 3
    assert d_json["open_alerts_count"] >= 1
    assert d_json["active_model"]["version"] == "v1.0.0-baseline"
    assert d_json["active_model"]["is_validated_production"] is False

    # 7. History search, filter, pagination, CSV formula escaping, & delete
    hist = client.get("/api/history?classification=GENUINE&page=1&page_size=5", headers=headers_a)
    assert hist.status_code == 200
    assert hist.json()["total"] == 1

    csv_exp = client.get(f"/api/reports/{gen_data['id']}/export?format=csv", headers=headers_a)
    assert csv_exp.status_code == 200
    assert "_cmd_genuine_call.wav" in csv_exp.text  # Filename sanitized against injection

    from app.api.history import _safe_csv_cell
    assert _safe_csv_cell("=SUM(A1)") == "'=SUM(A1)"

    # 8. Threat Intel & Prevention Centre
    intel = client.get("/api/threat-intel/matches", headers=headers_a)
    assert intel.status_code == 200
    assert intel.json()["tracked_suspicious_count"] >= 1

    hash_chk = client.post(
        "/api/threat-intel/check-hash",
        headers=headers_b,
        json={"sha256_hash": syn_data["fingerprint"]["sha256_hash"]},
    )
    assert hash_chk.status_code == 200
    assert hash_chk.json()["found"] is True
    assert hash_chk.json()["is_suspicious"] is True

    inc = client.post(
        "/api/prevention/incidents",
        headers=headers_a,
        json={
            "detection_id": syn_data["id"],
            "severity": "CRITICAL",
            "title": "Suspected CEO wire-fraud voice call",
            "description": "Caller requested urgent vendor transfer bypassing email approval.",
            "impersonated_context": "Executive / Finance",
        },
    )
    assert inc.status_code == 201
    alert_id = inc.json()["id"]
    ack = client.patch(
        f"/api/prevention/alerts/{alert_id}",
        headers=headers_a,
        json={"status": "ACKNOWLEDGED", "reporter_notes": "Verified via callback that CEO did not call."},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "ACKNOWLEDGED"

    # 9. Admin RBAC checks
    assert client.get("/api/admin/overview", headers=headers_a).status_code == 403

    admin_login = client.post(
        "/api/auth/login",
        json={"identifier": "admin_soc", "password": "AdminTest!2026"},
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    ov = client.get("/api/admin/overview", headers=admin_headers)
    assert ov.status_code == 200
    assert ov.json()["total_detections"] == 4
    assert ov.json()["total_users"] == 3

    health = client.get("/api/admin/health", headers=admin_headers)
    assert health.status_code == 200
    assert health.json()["database_status"] == "healthy"
    assert health.json()["model_weights_ready"] is True

    logs = client.get("/api/admin/audit-logs", headers=admin_headers)
    assert logs.status_code == 200
    assert len(logs.json()) >= 5

    # Delete retained record also cleans up encrypted audio file
    del_res = client.delete(f"/api/history/{syn_data['id']}", headers=headers_a)
    assert del_res.status_code == 200
    assert len(list((storage_dir / "audio").glob("*.enc"))) == 0
