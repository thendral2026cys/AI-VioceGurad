"""Database bootstrap helper for initial system policy, baseline model entry, and optional admin."""

import json
from pathlib import Path
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.tables import ModelVersion, SystemPolicy, User, UserPreference
from app.security.auth_utils import hash_password


def seed_initial_records(db: Session) -> None:
    settings = get_settings()

    if not db.query(SystemPolicy).first():
        db.add(
            SystemPolicy(
                default_retention_days=settings.DEFAULT_RETENTION_DAYS,
                max_retention_days=90,
                allow_user_audio_retention=True,
                require_explicit_consent=True,
                inconclusive_low_threshold=0.38,
                inconclusive_high_threshold=0.62,
            )
        )

    weights_file = settings.model_path / "voiceguard_cnn_v1.0.0-baseline.pt"
    report_file = settings.model_path / "model_report_v1.0.0-baseline.json"
    metrics = {}
    if report_file.exists():
        try:
            report_data = json.loads(report_file.read_text(encoding="utf-8"))
            metrics = report_data.get("test_metrics", {})
        except Exception:
            metrics = {}

    existing_model = db.query(ModelVersion).filter(ModelVersion.version == "v1.0.0-baseline").first()
    if not existing_model:
        db.add(
            ModelVersion(
                version="v1.0.0-baseline",
                architecture="VoiceGuardCNN (4-Block Log-Mel CNN + 16-Feature Acoustic Head)",
                training_dataset="Controlled Acoustic & Multi-TTS Baseline Corpus (Unvalidated on ASVspoof)",
                is_active=True,
                is_validated_production=False,
                accuracy=metrics.get("accuracy"),
                precision=metrics.get("precision"),
                recall=metrics.get("recall"),
                f1_score=metrics.get("f1_score"),
                roc_auc=metrics.get("roc_auc"),
                calibration_temperature=float(metrics.get("calibration_temperature", 1.0)),
                weights_path=str(weights_file),
                notes=(
                    "Local baseline neural detector. Provides real PyTorch inference on Log-Mel spectrograms "
                    "and forensic acoustic features; requires ASVspoof/WaveFake evaluation before production claims."
                ),
            )
        )
    elif metrics and existing_model.accuracy is None:
        existing_model.accuracy = metrics.get("accuracy")
        existing_model.precision = metrics.get("precision")
        existing_model.recall = metrics.get("recall")
        existing_model.f1_score = metrics.get("f1_score")
        existing_model.roc_auc = metrics.get("roc_auc")
        existing_model.calibration_temperature = float(metrics.get("calibration_temperature", 1.0))

    if settings.BOOTSTRAP_ADMIN_PASSWORD and not db.query(User).filter(User.role == "admin").first():
        admin_user = User(
            email=settings.BOOTSTRAP_ADMIN_EMAIL.strip().lower(),
            username=settings.BOOTSTRAP_ADMIN_USERNAME.strip(),
            full_name="SOC Administrator",
            password_hash=hash_password(settings.BOOTSTRAP_ADMIN_PASSWORD),
            role="admin",
            is_active=True,
        )
        db.add(admin_user)
        db.flush()
        db.add(UserPreference(user_id=admin_user.id, retain_audio_consent=False, retention_days=7))

    db.commit()
