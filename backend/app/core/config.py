from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env."""

    app_name: str = "Lost & Found Detective API"
    environment: str = "development"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Firebase
    firebase_credentials_path: str = "serviceAccountKey.json"
    firebase_credentials_json: str = ""
    firebase_storage_bucket: str = ""

    # Storage
    storage_backend: str = "local"
    local_upload_dir: str = "uploads"

    # Cloudinary (used when STORAGE_BACKEND=cloudinary)
    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""

    # AI
    gemini_api_key: str = ""
    gemini_text_model: str = "gemini-2.5-flash"
    gemini_embedding_model: str = "text-embedding-004"

    # Local Demo Mode (automatically active in development when Firebase isn't configured)
    enable_local_demo_mode: bool = True
    demo_secret_key: str = "lost-found-detective-local-demo-secret"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
