import io
import logging
import os
import uuid
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings
from app.core.firebase import get_storage_bucket

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB


async def validate_and_read_image(file: UploadFile) -> Tuple[bytes, str, str]:
    """Validate uploaded image file type & size and return (bytes, mime_type, ext)."""
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Please upload JPEG, PNG, WebP, or GIF.",
        )

    data = await file.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image exceeds the 8 MB size limit.",
        )

    return data, content_type, ALLOWED_IMAGE_TYPES[content_type]


def _upload_to_cloudinary(data: bytes, settings) -> str:
    if not (
        settings.cloudinary_cloud_name
        and settings.cloudinary_api_key
        and settings.cloudinary_api_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cloudinary credentials are not configured.",
        )

    try:
        import cloudinary.uploader
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cloudinary SDK is not installed on the server.",
        )

    try:
        result = cloudinary.uploader.upload(
            io.BytesIO(data),
            folder="lost-found-detective/items",
            public_id=uuid.uuid4().hex,
            resource_type="image",
            cloud_name=settings.cloudinary_cloud_name,
            api_key=settings.cloudinary_api_key,
            api_secret=settings.cloudinary_api_secret,
        )
        secure_url = result.get("secure_url") if isinstance(result, dict) else None
        if not secure_url:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Cloudinary upload did not return a secure URL.",
            )
        return secure_url
    except HTTPException:
        raise
    except Exception:
        logger.exception("Cloudinary image upload failed.")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to upload image to Cloudinary.",
        )


def save_image_bytes(data: bytes, mime_type: str, ext: str) -> str:
    """Save image bytes to Cloudinary, Firebase Storage, or local disk in dev."""
    settings = get_settings()
    filename = f"{uuid.uuid4().hex}{ext}"

    if settings.storage_backend == "cloudinary":
        return _upload_to_cloudinary(data, settings)

    is_production_or_vercel = bool(
        os.environ.get("VERCEL") or settings.environment == "production"
    )
    use_firebase = settings.storage_backend == "firebase" or is_production_or_vercel

    if use_firebase:
        if not settings.firebase_storage_bucket:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="FIREBASE_STORAGE_BUCKET must be configured for persistent production uploads.",
            )
        try:
            bucket = get_storage_bucket()
            blob = bucket.blob(f"items/{filename}")
            blob.upload_from_string(data, content_type=mime_type)
            blob.make_public()
            return blob.public_url
        except HTTPException:
            raise
        except RuntimeError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to upload image to Firebase Storage: {exc}",
            )

    backend_root = Path(__file__).resolve().parents[2]
    items_dir = backend_root / settings.local_upload_dir / "items"
    items_dir.mkdir(parents=True, exist_ok=True)
    target_path = items_dir / filename
    target_path.write_bytes(data)
    return f"/uploads/items/{filename}"
