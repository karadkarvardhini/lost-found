import uuid
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings
from app.core.firebase import get_storage_bucket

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


def save_image_bytes(data: bytes, mime_type: str, ext: str) -> str:
    """Save image bytes to configured storage backend and return its accessible URL."""
    settings = get_settings()
    filename = f"{uuid.uuid4().hex}{ext}"

    if settings.storage_backend == "firebase" and settings.firebase_storage_bucket:
        bucket = get_storage_bucket()
        blob = bucket.blob(f"items/{filename}")
        blob.upload_from_string(data, content_type=mime_type)
        blob.make_public()
        return blob.public_url

    backend_root = Path(__file__).resolve().parents[2]
    items_dir = backend_root / settings.local_upload_dir / "items"
    items_dir.mkdir(parents=True, exist_ok=True)
    target_path = items_dir / filename
    target_path.write_bytes(data)
    return f"/uploads/items/{filename}"
