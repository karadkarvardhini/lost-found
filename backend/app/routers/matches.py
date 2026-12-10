from typing import Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.firebase import get_firestore_client
from app.core.security import AuthenticatedUser, get_current_user
from app.models.schemas import MatchOut
from app.routers.items import _doc_to_item_out
from app.services.matching import run_matching_for_item

router = APIRouter(prefix="/matches", tags=["AI Matching"])


def _hydrate_matches(db, raw_matches: List[dict]) -> List[MatchOut]:
    item_cache: Dict[str, dict] = {}
    results: List[MatchOut] = []

    for m in raw_matches:
        lost_id = m.get("lostItemId")
        found_id = m.get("foundItemId")
        if not lost_id or not found_id:
            continue

        for item_id in (lost_id, found_id):
            if item_id not in item_cache:
                snap = db.collection("items").document(item_id).get()
                if snap.exists:
                    item_cache[item_id] = snap.to_dict() or {}

        if lost_id not in item_cache or found_id not in item_cache:
            continue

        results.append(
            MatchOut(
                id=m["id"],
                lost_item=_doc_to_item_out(lost_id, item_cache[lost_id]),
                found_item=_doc_to_item_out(found_id, item_cache[found_id]),
                scores=m["scores"],
                distance_km=m.get("distanceKm", 0.0),
                time_delta_hours=m.get("timeDeltaHours", 0.0),
                status=m.get("status", "pending"),
                created_at=m["createdAt"],
            )
        )

    results.sort(key=lambda item: item.scores.total, reverse=True)
    return results


@router.get("", response_model=List[MatchOut])
def list_my_matches(
    role: Optional[Literal["lost", "found"]] = Query(default=None),
    include_dismissed: bool = Query(default=False),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """List AI matches involving the authenticated user's lost or found items."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    match_map: Dict[str, dict] = {}

    if role in (None, "lost"):
        for snap in db.collection("matches").where("lostUserId", "==", current_user.uid).stream():
            match_map[snap.id] = {"id": snap.id, **(snap.to_dict() or {})}

    if role in (None, "found"):
        for snap in db.collection("matches").where("foundUserId", "==", current_user.uid).stream():
            match_map[snap.id] = {"id": snap.id, **(snap.to_dict() or {})}

    filtered = [
        m
        for m in match_map.values()
        if include_dismissed or m.get("status") != "dismissed"
    ]
    return _hydrate_matches(db, filtered)


@router.post("/scan/{item_id}", response_model=List[MatchOut])
def scan_matches_for_item(
    item_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Manually trigger an AI similarity + spatio-temporal scan for an item."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    snap = db.collection("items").document(item_id).get()
    if not snap.exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")

    item_doc = snap.to_dict() or {}
    if item_doc.get("userId") != current_user.uid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the item reporter can run a match scan.",
        )

    raw_matches = run_matching_for_item(db, item_id, item_doc)
    return _hydrate_matches(db, raw_matches)


@router.patch("/{match_id}/dismiss")
def dismiss_match(
    match_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Dismiss a false-positive match."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    ref = db.collection("matches").document(match_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    data = snap.to_dict() or {}
    if current_user.uid not in (data.get("lostUserId"), data.get("foundUserId")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only involved users can dismiss this match.",
        )

    ref.update({"status": "dismissed"})
    return {"id": match_id, "status": "dismissed"}
