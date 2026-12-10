import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status

from app.core.firebase import get_firestore_client
from app.core.security import AuthenticatedUser, get_current_user
from app.models.schemas import (
    ImageUploadOut,
    ItemCategory,
    ItemCreateIn,
    ItemOut,
    ItemStatusUpdateIn,
    ItemType,
)
from app.services.ai_service import (
    extract_image_tags,
    generate_image_embedding,
    generate_text_embedding,
    load_image_bytes_from_url,
)
from app.services.matching import build_item_text_blob, run_matching_for_item
from app.services.storage import save_image_bytes, validate_and_read_image

router = APIRouter(prefix="/items", tags=["Items"])


def _doc_to_item_out(doc_id: str, data: dict, match_count: int = 0) -> ItemOut:
    return ItemOut(
        id=doc_id,
        type=data["type"],
        user_id=data["userId"],
        user_name=data.get("userName"),
        title=data["title"],
        category=data.get("category", "other"),
        description=data["description"],
        ai_tags=data.get("aiTags", []),
        image_url=data.get("imageUrl"),
        location=data["location"],
        event_timestamp=data["eventTimestamp"],
        status=data.get("status", "open"),
        has_verification_questions=bool(data.get("hasVerificationQuestions", False)),
        match_count=match_count,
        created_at=data["createdAt"],
    )


@router.post("/upload-image", response_model=ImageUploadOut)
async def upload_item_image(
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Upload an item photo and return its URL plus AI-suggested tags."""
    data, mime_type, ext = await validate_and_read_image(file)
    image_url = save_image_bytes(data, mime_type, ext)
    suggested_tags = extract_image_tags(data, mime_type=mime_type)
    return ImageUploadOut(image_url=image_url, suggested_tags=suggested_tags)


@router.post("", response_model=ItemOut, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: ItemCreateIn,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Create a new Lost or Found item report, keeping verification secrets separate."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    now = datetime.now(timezone.utc)
    item_id = uuid.uuid4().hex
    clean_tags = [tag.strip().lower() for tag in payload.ai_tags if tag.strip()][:12]
    has_questions = bool(
        payload.type == "found"
        and (payload.verification_questions or (payload.finder_private_notes or "").strip())
    )

    user_name = current_user.name or (
        current_user.email.split("@")[0] if current_user.email else "Detective User"
    )

    image_embedding: List[float] = []
    visual_summary = ""
    if payload.image_url:
        loaded = load_image_bytes_from_url(payload.image_url)
        if loaded:
            img_bytes, mime_type = loaded
            image_embedding, visual_summary = generate_image_embedding(img_bytes, mime_type)

    item_doc = {
        "type": payload.type,
        "userId": current_user.uid,
        "userName": user_name,
        "title": payload.title.strip(),
        "category": payload.category,
        "description": payload.description.strip(),
        "aiTags": clean_tags,
        "imageUrl": payload.image_url,
        "visualSummary": visual_summary,
        "imageEmbedding": image_embedding,
        "location": payload.location.model_dump(),
        "eventTimestamp": payload.event_timestamp,
        "status": "open",
        "hasVerificationQuestions": has_questions,
        "createdAt": now,
    }
    item_doc["textEmbedding"] = generate_text_embedding(build_item_text_blob(item_doc))

    db.collection("items").document(item_id).set(item_doc)

    # Store sensitive ownership verification ground truth strictly in item_secrets
    if payload.type == "found" and has_questions:
        secret_doc = {
            "itemId": item_id,
            "finderId": current_user.uid,
            "finderPrivateNotes": (payload.finder_private_notes or "").strip(),
            "verificationQuestions": [
                {
                    "id": f"q_{idx + 1}",
                    "question": q.question.strip(),
                    "expectedAnswer": q.expected_answer.strip(),
                }
                for idx, q in enumerate(payload.verification_questions)
            ],
            "createdAt": now,
        }
        db.collection("item_secrets").document(item_id).set(secret_doc)

    matches = run_matching_for_item(db, item_id, item_doc)
    return _doc_to_item_out(item_id, item_doc, match_count=len(matches))


@router.get("", response_model=List[ItemOut])
def list_items(
    type: Optional[ItemType] = Query(default=None),
    category: Optional[ItemCategory] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=100),
    user_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
):
    """List reported lost and found items with optional filters."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    query = db.collection("items")
    if type:
        query = query.where("type", "==", type)
    if category:
        query = query.where("category", "==", category)
    if user_id:
        query = query.where("userId", "==", user_id)

    docs = list(query.stream())
    items = [_doc_to_item_out(doc.id, doc.to_dict() or {}) for doc in docs]

    if search:
        term = search.strip().lower()
        items = [
            item
            for item in items
            if term in item.title.lower()
            or term in item.description.lower()
            or term in item.location.address.lower()
            or any(term in tag for tag in item.ai_tags)
        ]

    items.sort(key=lambda item: item.created_at, reverse=True)
    return items[:limit]


@router.get("/{item_id}", response_model=ItemOut)
def get_item(item_id: str):
    """Get a single item's public details."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    snap = db.collection("items").document(item_id).get()
    if not snap.exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")

    return _doc_to_item_out(snap.id, snap.to_dict() or {})


@router.patch("/{item_id}/status", response_model=ItemOut)
def update_item_status(
    item_id: str,
    payload: ItemStatusUpdateIn,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Allow the item reporter to update the status (e.g. mark resolved)."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    doc_ref = db.collection("items").document(item_id)
    snap = doc_ref.get()
    if not snap.exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")

    data = snap.to_dict() or {}
    if data.get("userId") != current_user.uid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the item reporter can update its status.",
        )

    doc_ref.update({"status": payload.status})
    data["status"] = payload.status
    return _doc_to_item_out(snap.id, data)
