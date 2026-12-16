"""AI-VoiceGuard FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.detection import router as detection_router
from app.api.history import router as history_router
from app.api.prevention import router as prevention_router
from app.api.threat_intel import router as threat_intel_router
from app.core.config import get_settings
from app.database.seed import seed_initial_records
from app.database.session import SessionLocal, init_db
from app.security.middleware import configure_security


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_directories()
    init_db()
    db = SessionLocal()
    try:
        seed_initial_records(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="AI Voice Cloning Detection and Impersonation Prevention Platform",
        lifespan=lifespan,
    )

    configure_security(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    app.include_router(auth_router)
    app.include_router(detection_router)
    app.include_router(history_router)
    app.include_router(dashboard_router)
    app.include_router(threat_intel_router)
    app.include_router(prevention_router)
    app.include_router(admin_router)

    @app.get("/api/health", tags=["System"])
    def health_check():
        return {"status": "ok", "service": settings.APP_NAME, "env": settings.APP_ENV}

    return app


app = create_app()
