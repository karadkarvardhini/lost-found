import json
import logging
from pathlib import Path
from typing import Optional

import firebase_admin
from firebase_admin import credentials, firestore, storage

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_firebase_initialized = False
_firebase_error: Optional[str] = None


def init_firebase() -> bool:
    """Initialize Firebase Admin SDK once. Returns True if ready, False otherwise."""
    global _firebase_initialized, _firebase_error

    if firebase_admin._apps:
        _firebase_initialized = True
        _firebase_error = None
        return True

    settings = get_settings()
    cred = None

    try:
        if settings.firebase_credentials_json:
            cred_dict = json.loads(settings.firebase_credentials_json)
            cred = credentials.Certificate(cred_dict)
        else:
            cred_path = Path(settings.firebase_credentials_path)
            if not cred_path.is_absolute():
                # Resolve relative to backend/ directory
                backend_root = Path(__file__).resolve().parents[2]
                cred_path = backend_root / cred_path

            if cred_path.exists():
                cred = credentials.Certificate(str(cred_path))
            else:
                _firebase_initialized = False
                _firebase_error = (
                    f"Firebase credentials not found at '{cred_path}'. "
                    "Add serviceAccountKey.json or set FIREBASE_CREDENTIALS_JSON in backend/.env."
                )
                logger.warning(_firebase_error)
                return False

        options = {}
        if settings.firebase_storage_bucket:
            options["storageBucket"] = settings.firebase_storage_bucket

        firebase_admin.initialize_app(cred, options or None)
        _firebase_initialized = True
        _firebase_error = None
        logger.info("Firebase Admin SDK initialized successfully.")
        return True
    except Exception as exc:
        _firebase_initialized = False
        _firebase_error = f"Firebase initialization failed: {exc}"
        logger.exception(_firebase_error)
        return False


def get_firebase_status() -> dict:
    return {
        "initialized": _firebase_initialized,
        "error": _firebase_error,
    }


def is_demo_mode_active() -> bool:
    settings = get_settings()
    return (
        settings.environment == "development"
        and settings.enable_local_demo_mode
        and not _firebase_initialized
    )


def get_firestore_client():
    """Return Firestore client, or local JSON store in development demo mode."""
    if not _firebase_initialized and not init_firebase():
        if is_demo_mode_active():
            from app.core.local_db import get_local_firestore_client

            return get_local_firestore_client()
        raise RuntimeError(_firebase_error or "Firebase is not initialized.")
    return firestore.client()


def get_storage_bucket():
    """Return the configured Firebase Storage bucket."""
    if not _firebase_initialized and not init_firebase():
        raise RuntimeError(_firebase_error or "Firebase is not initialized.")
    return storage.bucket()
