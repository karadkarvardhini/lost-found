import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.firebase import get_firebase_status, init_firebase, is_demo_mode_active
from app.routers import auth as auth_router
from app.routers import claims as claims_router
from app.routers import items as items_router
from app.routers import matches as matches_router
from app.routers import notifications as notifications_router


def _should_mount_local_uploads(settings) -> bool:
    return (
        settings.storage_backend == "local"
        and not os.environ.get("VERCEL")
        and settings.environment != "production"
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if _should_mount_local_uploads(settings):
        upload_dir = Path(__file__).resolve().parents[1] / settings.local_upload_dir
        upload_dir.mkdir(parents=True, exist_ok=True)

    # Attempt Firebase initialization (non-fatal during initial setup)
    init_firebase()
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="AI-powered Lost & Found matching, spatio-temporal scoring, and ownership verification API.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Serve local uploads only in local non-serverless development mode
    if _should_mount_local_uploads(settings):
        upload_dir = Path(__file__).resolve().parents[1] / settings.local_upload_dir
        upload_dir.mkdir(parents=True, exist_ok=True)
        app.mount("/uploads", StaticFiles(directory=str(upload_dir)), name="uploads")

    app.include_router(auth_router.router, prefix="/api")
    app.include_router(items_router.router, prefix="/api")
    app.include_router(matches_router.router, prefix="/api")
    app.include_router(claims_router.router, prefix="/api")
    app.include_router(notifications_router.router, prefix="/api")

    @app.get("/health", tags=["System"])
    @app.get("/api/health", tags=["System"])
    def health_check():
        fb_status = get_firebase_status()
        return {
            "status": "ok",
            "app": settings.app_name,
            "environment": settings.environment,
            "firebase": fb_status,
            "demo_mode_active": is_demo_mode_active(),
            "storage_backend": settings.storage_backend,
            "ai_configured": bool(settings.gemini_api_key),
        }

    return app


app = create_app()
