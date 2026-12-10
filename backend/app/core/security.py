import base64
import hashlib
import hmac
import json
import time
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth as firebase_auth
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.firebase import get_firebase_status, init_firebase, is_demo_mode_active

bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    """Verified user identity extracted from Firebase ID token or local demo token."""

    uid: str
    email: Optional[str] = None
    name: Optional[str] = None
    picture: Optional[str] = None
    email_verified: bool = False


def create_demo_token(uid: str, email: str, name: str) -> str:
    """Create an HMAC-signed local demo token when running without Firebase in dev."""
    settings = get_settings()
    payload = {
        "uid": uid,
        "email": email,
        "name": name,
        "exp": int(time.time()) + 60 * 60 * 24 * 7,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(
        settings.demo_secret_key.encode("utf-8"), b64.encode("ascii"), hashlib.sha256
    ).hexdigest()
    return f"demo.{b64}.{sig}"


def _verify_demo_token(token: str) -> AuthenticatedUser:
    settings = get_settings()
    parts = token.split(".")
    if len(parts) != 3 or parts[0] != "demo":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid demo authentication token.",
        )

    _, b64, sig = parts
    expected_sig = hmac.new(
        settings.demo_secret_key.encode("utf-8"), b64.encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid demo token signature.",
        )

    padded = b64 + "=" * (-len(b64) % 4)
    payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Demo session expired. Please sign in again.",
        )

    return AuthenticatedUser(
        uid=payload["uid"],
        email=payload.get("email"),
        name=payload.get("name"),
        email_verified=True,
    )


def _verify_token(token: str) -> AuthenticatedUser:
    if token.startswith("demo."):
        if not is_demo_mode_active():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Demo mode is disabled when Firebase is active or in production.",
            )
        return _verify_demo_token(token)

    if not get_firebase_status()["initialized"] and not init_firebase():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase Admin is not configured on the backend yet.",
        )

    try:
        decoded = firebase_auth.verify_id_token(token)
    except firebase_auth.ExpiredIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AuthenticatedUser(
        uid=decoded["uid"],
        email=decoded.get("email"),
        name=decoded.get("name"),
        picture=decoded.get("picture"),
        email_verified=bool(decoded.get("email_verified", False)),
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """Require a valid Firebase or local demo Bearer token."""
    if not credentials or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _verify_token(credentials.credentials)


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[AuthenticatedUser]:
    """Verify Bearer token if provided; return None for anonymous requests."""
    if not credentials or not credentials.credentials:
        return None
    return _verify_token(credentials.credentials)
