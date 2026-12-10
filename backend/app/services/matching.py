import math
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from app.services.ai_service import cosine_similarity, generate_text_embedding

MATCH_THRESHOLD = 0.50


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in kilometers between two GPS coordinates."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


def compute_location_score(distance_km: float) -> float:
    """Exponential distance decay: ~0.82 at 1 km, ~0.37 at 5 km."""
    return math.exp(-max(0.0, distance_km) / 5.0)


def _ensure_utc(dt: Any) -> datetime:
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_time_score(lost_ts: Any, found_ts: Any) -> Tuple[float, float]:
    """Score temporal plausibility (found at/after lost) and return (score, delta_hours)."""
    lost_dt = _ensure_utc(lost_ts)
    found_dt = _ensure_utc(found_ts)
    delta_hours = (found_dt - lost_dt).total_seconds() / 3600.0

    if delta_hours >= -2.0:
        # Causal timeline (with 2-hour clock/memory grace window); 1-week decay
        score = math.exp(-max(0.0, delta_hours) / 168.0)
    elif delta_hours >= -24.0:
        score = 0.25
    else:
        # Found over a day before reported lost -> unlikely match
        score = 0.05

    return score, round(delta_hours, 2)


def build_item_text_blob(item_doc: Dict[str, Any]) -> str:
    tags = " ".join(item_doc.get("aiTags") or [])
    visual_summary = item_doc.get("visualSummary") or ""
    return (
        f"{item_doc.get('title', '')} "
        f"{item_doc.get('category', '')} "
        f"{item_doc.get('description', '')} "
        f"{tags} {visual_summary}"
    ).strip()


def score_item_pair(lost_item: Dict[str, Any], found_item: Dict[str, Any]) -> Dict[str, Any]:
    """Compute multi-modal (image + text) and spatio-temporal (location + time) match scores."""
    # 1. Text similarity
    lost_txt_emb = lost_item.get("textEmbedding") or generate_text_embedding(
        build_item_text_blob(lost_item)
    )
    found_txt_emb = found_item.get("textEmbedding") or generate_text_embedding(
        build_item_text_blob(found_item)
    )
    text_score = cosine_similarity(lost_txt_emb, found_txt_emb)

    # 2. Image similarity (only when both items have compatible image embeddings)
    lost_img_emb = lost_item.get("imageEmbedding") or []
    found_img_emb = found_item.get("imageEmbedding") or []
    has_both_images = bool(
        lost_img_emb and found_img_emb and len(lost_img_emb) == len(found_img_emb)
    )
    image_score = cosine_similarity(lost_img_emb, found_img_emb) if has_both_images else 0.0

    # 3. Geographical proximity
    loc_a = lost_item.get("location") or {}
    loc_b = found_item.get("location") or {}
    distance_km = round(
        haversine_km(
            float(loc_a.get("lat", 0.0)),
            float(loc_a.get("lng", 0.0)),
            float(loc_b.get("lat", 0.0)),
            float(loc_b.get("lng", 0.0)),
        ),
        2,
    )
    location_score = compute_location_score(distance_km)

    # 4. Temporal plausibility
    time_score, delta_hours = compute_time_score(
        lost_item.get("eventTimestamp"), found_item.get("eventTimestamp")
    )

    # Weighted fusion with dynamic image-presence fallback
    if has_both_images:
        total = (
            0.40 * image_score
            + 0.30 * text_score
            + 0.20 * location_score
            + 0.10 * time_score
        )
    else:
        total = 0.55 * text_score + 0.30 * location_score + 0.15 * time_score

    # Penalize mismatched explicit categories (unless either is "other")
    cat_lost = lost_item.get("category", "other")
    cat_found = found_item.get("category", "other")
    if cat_lost != cat_found and "other" not in (cat_lost, cat_found):
        total *= 0.65

    total = max(0.0, min(1.0, total))

    return {
        "scores": {
            "image": round(image_score, 4),
            "text": round(text_score, 4),
            "location": round(location_score, 4),
            "time": round(time_score, 4),
            "total": round(total, 4),
        },
        "distance_km": distance_km,
        "time_delta_hours": delta_hours,
    }


def _create_match_notifications(
    db: Any,
    match_id: str,
    lost_item: Dict[str, Any],
    found_item: Dict[str, Any],
    total_score: float,
    now: datetime,
) -> None:
    pct = int(round(total_score * 100))
    recipients = [
        (
            lost_item["userId"],
            f"Potential {pct}% match for your lost \"{lost_item['title']}\"",
            f"A found item \"{found_item['title']}\" near {found_item['location']['address']} matched your report.",
        ),
        (
            found_item["userId"],
            f"Potential {pct}% match for found \"{found_item['title']}\"",
            f"A lost item report \"{lost_item['title']}\" near {lost_item['location']['address']} matched what you found.",
        ),
    ]

    seen_users = set()
    for user_id, title, message in recipients:
        if not user_id or user_id in seen_users:
            continue
        seen_users.add(user_id)
        notif_id = f"notif_{match_id}_{user_id}"
        db.collection("notifications").document(notif_id).set(
            {
                "id": notif_id,
                "userId": user_id,
                "type": "potential_match",
                "matchId": match_id,
                "title": title,
                "message": message,
                "read": False,
                "createdAt": now,
            }
        )


def run_matching_for_item(
    db: Any, source_item_id: str, source_item_doc: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """Find opposite-type open items, score matches, persist above threshold, and notify users."""
    source_type = source_item_doc.get("type")
    target_type = "found" if source_type == "lost" else "lost"
    now = datetime.now(timezone.utc)

    candidates = list(db.collection("items").where("type", "==", target_type).stream())
    created_matches: List[Dict[str, Any]] = []

    for snap in candidates:
        if snap.id == source_item_id:
            continue
        cand_doc = snap.to_dict() or {}
        if cand_doc.get("status") == "resolved":
            continue

        if source_type == "lost":
            lost_id, lost_doc = source_item_id, source_item_doc
            found_id, found_doc = snap.id, cand_doc
        else:
            lost_id, lost_doc = snap.id, cand_doc
            found_id, found_doc = source_item_id, source_item_doc

        result = score_item_pair(lost_doc, found_doc)
        if result["scores"]["total"] < MATCH_THRESHOLD:
            continue

        match_id = f"{lost_id}_{found_id}"
        match_ref = db.collection("matches").document(match_id)
        existing = match_ref.get()
        existing_status = (existing.to_dict() or {}).get("status") if existing.exists else None
        if existing_status == "dismissed":
            continue

        match_data = {
            "lostItemId": lost_id,
            "foundItemId": found_id,
            "lostUserId": lost_doc["userId"],
            "foundUserId": found_doc["userId"],
            "scores": result["scores"],
            "distanceKm": result["distance_km"],
            "timeDeltaHours": result["time_delta_hours"],
            "status": existing_status or "pending",
            "createdAt": (existing.to_dict() or {}).get("createdAt", now) if existing.exists else now,
            "updatedAt": now,
        }
        match_ref.set(match_data)

        if not existing.exists:
            _create_match_notifications(
                db=db,
                match_id=match_id,
                lost_item=lost_doc,
                found_item=found_doc,
                total_score=result["scores"]["total"],
                now=now,
            )

        created_matches.append({"id": match_id, **match_data})

    created_matches.sort(key=lambda m: m["scores"]["total"], reverse=True)
    return created_matches
