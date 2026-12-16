"""Centralized environment-based configuration for AI-VoiceGuard."""

from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AI-VoiceGuard"
    APP_ENV: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str = f"sqlite:///{(PROJECT_ROOT / 'storage' / 'voiceguard.db').as_posix()}"

    JWT_SECRET_KEY: str = "dev-insecure-change-me-before-production-000000000000"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    ENCRYPTION_KEY: str = ""

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    MAX_UPLOAD_BYTES: int = 26_214_400  # 25 MB
    MIN_AUDIO_SECONDS: float = 0.5
    MAX_AUDIO_SECONDS: float = 180.0
    DEFAULT_RETENTION_DAYS: int = 7

    STORAGE_DIR: str = str(PROJECT_ROOT / "storage")
    MODEL_DIR: str = str(PROJECT_ROOT / "models")

    BOOTSTRAP_ADMIN_EMAIL: str = "admin@voiceguard.local"
    BOOTSTRAP_ADMIN_USERNAME: str = "soc_admin"
    BOOTSTRAP_ADMIN_PASSWORD: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        p = Path(self.STORAGE_DIR)
        if not p.is_absolute():
            p = (BACKEND_DIR / p).resolve()
        return p

    @property
    def audio_storage_path(self) -> Path:
        return self.storage_path / "audio"

    @property
    def reports_storage_path(self) -> Path:
        return self.storage_path / "reports"

    @property
    def model_path(self) -> Path:
        p = Path(self.MODEL_DIR)
        if not p.is_absolute():
            p = (BACKEND_DIR / p).resolve()
        return p

    def ensure_directories(self) -> None:
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.audio_storage_path.mkdir(parents=True, exist_ok=True)
        self.reports_storage_path.mkdir(parents=True, exist_ok=True)
        self.model_path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
