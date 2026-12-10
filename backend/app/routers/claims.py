import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.firebase import get_firestore_client
from app.core.security import AuthenticatedUser, get_current_user
from app.models.schemas import (
    ClaimCreateIn,
    ClaimDecisionIn,
    ClaimOut,
    PublicQuestionOut,
    SuggestedQuestionOut,
    SuggestQuestionsIn,
)
from app.services.verification import evaluate_claim_answers, suggest_verification_questions

router = APIRouter(prefix="/claims", tags=["Ownership Verification"])

_DEFAULT_FALLBACK_QUESTION = {
    "id": "q_default",
    "question": "Describe one specific distinguishing detail, inside item, or mark not visible in the public post.",
}


def _claim_doc_to_out(doc_id: str, data: dict) -> ClaimOut:
    approved = data.get("status") == "approved"
    return ClaimOut(
        id=doc_id,
        match_id=data["matchId"],
        lost_item_id=data["lostItemId"],
        found_item_id=data["foundItemId"],
        lost_item_title=data.get("lostItemTitle", ""),
        found_item_title=data.get("foundItemTitle", ""),
        claimant_id=data["claimantId"],
        claimant_name=data.get("claimantName"),
        finder_id=data["finderId"],
        questions=[PublicQuestionOut(**q) for q in data.get("questions", [])],
        submitted_answers=data.get("submittedAnswers", []),
        additional_proof=data.get("additionalProof"),
        ai_confidence=float(data.get("aiConfidence", 0.0)),
        ai_reasoning=data.get("aiReasoning", ""),
        status=data.get("status", "pending_review"),
        handoff_contact=data.get("handoffContact") if approved else None,
        handoff_note=data.get("handoffNote") if approved else None,
        created_at=data["createdAt"],
    )


@router.post("/suggest-questions", response_model=List[SuggestedQuestionOut])
def generate_suggested_questions(
    payload: SuggestQuestionsIn,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Suggest relevant ownership verification questions when reporting a found item."""
    suggestions = suggest_verification_questions(
        title=payload.title,
        category=payload.category,
        description=payload.description,
        finder_private_notes=payload.finder_private_notes or "",
        image_url=payload.image_url,
    )
    return [SuggestedQuestionOut(**item) for item in suggestions]


@router.get("/match/{match_id}/questions", response_model=List[PublicQuestionOut])
def get_verification_questions_for_match(
    match_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Return ONLY the verification questions (never expected answers) for a match."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    match_snap = db.collection("matches").document(match_id).get()
    if not match_snap.exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    match_data = match_snap.to_dict() or {}
    if current_user.uid not in (match_data.get("lostUserId"), match_data.get("foundUserId")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only users involved in this match can view verification questions.",
        )

    secret_snap = db.collection("item_secrets").document(match_data["foundItemId"]).get()
    if secret_snap.exists:
        secret_data = secret_snap.to_dict() or {}
        qs = secret_data.get("verificationQuestions") or []
        if qs:
            return [PublicQuestionOut(id=q["id"], question=q["question"]) for q in qs]

    return [PublicQuestionOut(**_DEFAULT_FALLBACK_QUESTION)]


@router.post("", response_model=ClaimOut, status_code=status.HTTP_201_CREATED)
def submit_ownership_claim(
    payload: ClaimCreateIn,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Submit ownership verification answers for a matched found item."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    match_ref = db.collection("matches").document(payload.match_id)
    match_snap = match_ref.get()
    if not match_snap.exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    match_data = match_snap.to_dict() or {}
    if match_data.get("lostUserId") != current_user.uid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lost item owner can submit an ownership claim.",
        )

    found_item_id = match_data["foundItemId"]
    lost_item_id = match_data["lostItemId"]

    lost_snap = db.collection("items").document(lost_item_id).get()
    found_snap = db.collection("items").document(found_item_id).get()
    lost_title = (lost_snap.to_dict() or {}).get("title", "Lost Item") if lost_snap.exists else "Lost Item"
    found_title = (found_snap.to_dict() or {}).get("title", "Found Item") if found_snap.exists else "Found Item"

    secret_snap = db.collection("item_secrets").document(found_item_id).get()
    secret_data = (secret_snap.to_dict() or {}) if secret_snap.exists else {}
    secret_questions = secret_data.get("verificationQuestions") or []
    finder_notes = secret_data.get("finderPrivateNotes", "")

    public_questions = (
        [{"id": q["id"], "question": q["question"]} for q in secret_questions]
        if secret_questions
        else [_DEFAULT_FALLBACK_QUESTION]
    )

    submitted_dicts = [a.model_dump() for a in payload.answers]
    ai_confidence, ai_reasoning = evaluate_claim_answers(
        questions_with_expected=secret_questions,
        submitted_answers=submitted_dicts,
        finder_private_notes=finder_notes,
    )

    now = datetime.now(timezone.utc)
    claim_id = uuid.uuid4().hex
    claimant_name = current_user.name or (
        current_user.email.split("@")[0] if current_user.email else "Claimant"
    )

    claim_doc = {
        "matchId": payload.match_id,
        "lostItemId": lost_item_id,
        "foundItemId": found_item_id,
        "lostItemTitle": lost_title,
        "foundItemTitle": found_title,
        "claimantId": current_user.uid,
        "claimantName": claimant_name,
        "claimantEmail": current_user.email,
        "finderId": match_data["foundUserId"],
        "questions": public_questions,
        "submittedAnswers": submitted_dicts,
        "additionalProof": (payload.additional_proof or "").strip() or None,
        "aiConfidence": ai_confidence,
        "aiReasoning": ai_reasoning,
        "status": "pending_review",
        "handoffContact": None,
        "handoffNote": None,
        "createdAt": now,
    }

    db.collection("claims").document(claim_id).set(claim_doc)
    match_ref.update({"status": "verification_in_progress", "updatedAt": now})

    # Notify the finder
    if match_data["foundUserId"] != current_user.uid:
        pct = int(round(ai_confidence * 100))
        notif_id = f"notif_claim_{claim_id}"
        db.collection("notifications").document(notif_id).set(
            {
                "id": notif_id,
                "userId": match_data["foundUserId"],
                "type": "claim_submitted",
                "matchId": payload.match_id,
                "title": f"Ownership claim submitted for \"{found_title}\"",
                "message": f"{claimant_name} answered your verification questions (AI confidence: {pct}%).",
                "read": False,
                "createdAt": now,
            }
        )

    return _claim_doc_to_out(claim_id, claim_doc)


@router.get("", response_model=List[ClaimOut])
def list_my_claims(current_user: AuthenticatedUser = Depends(get_current_user)):
    """List claims where the user is either the claimant or the finder."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    claim_map = {}
    for snap in db.collection("claims").where("claimantId", "==", current_user.uid).stream():
        claim_map[snap.id] = snap.to_dict() or {}
    for snap in db.collection("claims").where("finderId", "==", current_user.uid).stream():
        claim_map[snap.id] = snap.to_dict() or {}

    results = [_claim_doc_to_out(cid, data) for cid, data in claim_map.items()]
    results.sort(key=lambda c: c.created_at, reverse=True)
    return results


@router.post("/{claim_id}/decision", response_model=ClaimOut)
def decide_claim(
    claim_id: str,
    payload: ClaimDecisionIn,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Allow the finder to approve or reject an ownership claim."""
    try:
        db = get_firestore_client()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    claim_ref = db.collection("claims").document(claim_id)
    claim_snap = claim_ref.get()
    if not claim_snap.exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Claim not found.")

    claim_data = claim_snap.to_dict() or {}
    if claim_data.get("finderId") != current_user.uid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the finder of the item can approve or reject this claim.",
        )

    now = datetime.now(timezone.utc)
    handoff_contact = current_user.email if payload.decision == "approved" else None
    handoff_note = (payload.handoff_note or "").strip() or None if payload.decision == "approved" else None

    updates = {
        "status": payload.decision,
        "handoffContact": handoff_contact,
        "handoffNote": handoff_note,
        "decidedAt": now,
    }
    claim_ref.update(updates)
    claim_data.update(updates)

    match_ref = db.collection("matches").document(claim_data["matchId"])
    if payload.decision == "approved":
        match_ref.update({"status": "verified", "updatedAt": now})
        db.collection("items").document(claim_data["lostItemId"]).update({"status": "resolved"})
        db.collection("items").document(claim_data["foundItemId"]).update({"status": "resolved"})
        notif_type = "claim_approved"
        notif_title = f"Ownership verified for \"{claim_data.get('foundItemTitle', 'Found Item')}\"!"
        notif_msg = "The finder approved your claim. Open Matches -> Claims to view handoff details."
    else:
        match_ref.update({"status": "pending", "updatedAt": now})
        notif_type = "claim_rejected"
        notif_title = f"Claim declined for \"{claim_data.get('foundItemTitle', 'Found Item')}\""
        notif_msg = "The finder determined the verification answers did not match."

    if claim_data["claimantId"] != current_user.uid:
        notif_id = f"notif_decision_{claim_id}"
        db.collection("notifications").document(notif_id).set(
            {
                "id": notif_id,
                "userId": claim_data["claimantId"],
                "type": notif_type,
                "matchId": claim_data["matchId"],
                "title": notif_title,
                "message": notif_msg,
                "read": False,
                "createdAt": now,
            }
        )

    return _claim_doc_to_out(claim_id, claim_data)
