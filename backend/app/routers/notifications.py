from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.firebase import get_firestore_client
from app.core.security import AuthenticatedUser, get_current_user
from app.models.schemas import NotificationOut

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _doc_to_notification(doc_id: str, data: dict) -> NotificationOut:
    return NotificationOut(
        id=doc_id,
        user_id=data["userId"],
        type=data.get("type", "info"),
        match_id=data.get("matchId"),
        title=data.get("title", ""),
        message=data.get("message", ""),
        read=bool(data.get("read", False)),
        created_at=data["createdAt"],
    )


@router.get("", response_model=List[NotificationOut])
def list_notifications(
    limit: int = Query(default=30, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """List the authenticated user's notifications, newest first."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    snaps = list(db.collection("notifications").where("userId", "==", current_user.uid).stream())
    items = [_doc_to_notification(snap.id, snap.to_dict() or {}) for snap in snaps]
    items.sort(key=lambda n: n.created_at, reverse=True)
    return items[:limit]


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Mark a single notification as read."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    ref = db.collection("notifications").document(notification_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")

    data = snap.to_dict() or {}
    if data.get("userId") != current_user.uid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only mark your own notifications as read.",
        )

    ref.update({"read": True})
    data["read"] = True
    return _doc_to_notification(snap.id, data)


@router.post("/read-all")
def mark_all_notifications_read(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Mark all unread notifications for the authenticated user as read."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    snaps = list(db.collection("notifications").where("userId", "==", current_user.uid).stream())
    updated = 0
    for snap in snaps:
        data = snap.to_dict() or {}
        if not data.get("read"):
            db.collection("notifications").document(snap.id).update({"read": True})
            updated += 1

    return {"updated": updated}
