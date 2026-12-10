import hashlib
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.firebase import get_firestore_client, is_demo_mode_active
from app.core.security import AuthenticatedUser, create_demo_token, get_current_user
from app.models.schemas import UserProfileOut, UserProfileSyncIn

router = APIRouter(prefix="/auth", tags=["Authentication"])


class DemoLoginIn(BaseModel):
    email: str = Field(..., min_length=3, max_length=120)
    display_name: str = Field(default="", max_length=100)


class DemoLoginOut(BaseModel):
    access_token: str
    user: UserProfileOut


@router.post("/demo-login", response_model=DemoLoginOut)
def demo_login(payload: DemoLoginIn):
    """Sign in or create a local demo account when Firebase is not configured."""
    if not is_demo_mode_active():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Local demo login is disabled because Firebase is active or environment is production.",
        )

    email = payload.email.strip().lower()
    uid = "demo_" + hashlib.sha256(email.encode("utf-8")).hexdigest()[:16]
    name = payload.display_name.strip() or email.split("@")[0].title()
    token = create_demo_token(uid=uid, email=email, name=name)

    db = get_firestore_client()
    now = datetime.now(timezone.utc)
    user_ref = db.collection("users").document(uid)
    snap = user_ref.get()
    if snap.exists:
        existing = snap.to_dict() or {}
        final_name = payload.display_name.strip() or existing.get("displayName") or name
        created_at = existing.get("createdAt") or now
        user_ref.update({"displayName": final_name, "updatedAt": now})
    else:
        final_name = name
        created_at = now
        user_ref.set(
            {
                "uid": uid,
                "email": email,
                "displayName": final_name,
                "photoURL": None,
                "emailVerified": True,
                "createdAt": created_at,
                "updatedAt": now,
            }
        )

    return DemoLoginOut(
        access_token=token,
        user=UserProfileOut(
            uid=uid,
            email=email,
            display_name=final_name,
            email_verified=True,
            created_at=created_at,
            updated_at=now,
        ),
    )


@router.post("/sync", response_model=UserProfileOut)
def sync_user_profile(
    payload: UserProfileSyncIn = UserProfileSyncIn(),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Create or update the authenticated user's Firestore profile."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    now = datetime.now(timezone.utc)
    user_ref = db.collection("users").document(current_user.uid)
    snapshot = user_ref.get()

    display_name = (
        payload.display_name
        or current_user.name
        or (current_user.email.split("@")[0] if current_user.email else "Detective User")
    )

    if snapshot.exists:
        existing = snapshot.to_dict() or {}
        created_at = existing.get("createdAt") or now
        update_data = {
            "email": current_user.email,
            "displayName": payload.display_name or existing.get("displayName") or display_name,
            "photoURL": current_user.picture or existing.get("photoURL"),
            "emailVerified": current_user.email_verified,
            "updatedAt": now,
        }
        user_ref.update(update_data)
        final_name = update_data["displayName"]
        final_photo = update_data["photoURL"]
    else:
        created_at = now
        final_name = display_name
        final_photo = current_user.picture
        user_ref.set(
            {
                "uid": current_user.uid,
                "email": current_user.email,
                "displayName": final_name,
                "photoURL": final_photo,
                "emailVerified": current_user.email_verified,
                "createdAt": created_at,
                "updatedAt": now,
            }
        )

    return UserProfileOut(
        uid=current_user.uid,
        email=current_user.email,
        display_name=final_name,
        photo_url=final_photo,
        email_verified=current_user.email_verified,
        created_at=created_at,
        updated_at=now,
    )


@router.get("/me", response_model=UserProfileOut)
def get_my_profile(current_user: AuthenticatedUser = Depends(get_current_user)):
    """Return the authenticated user's profile from Firestore (or token fallback)."""
    try:
        db = get_firestore_client()
        snapshot = db.collection("users").document(current_user.uid).get()
        if snapshot.exists:
            data = snapshot.to_dict() or {}
            return UserProfileOut(
                uid=current_user.uid,
                email=data.get("email") or current_user.email,
                display_name=data.get("displayName") or current_user.name,
                photo_url=data.get("photoURL") or current_user.picture,
                email_verified=bool(data.get("emailVerified", current_user.email_verified)),
                created_at=data.get("createdAt"),
                updated_at=data.get("updatedAt"),
            )
    except RuntimeError:
        pass

    return UserProfileOut(
        uid=current_user.uid,
        email=current_user.email,
        display_name=current_user.name,
        photo_url=current_user.picture,
        email_verified=current_user.email_verified,
    )
