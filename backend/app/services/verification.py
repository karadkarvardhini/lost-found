import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import get_settings
from app.services.ai_service import (
    cosine_similarity,
    generate_text_embedding,
    load_image_bytes_from_url,
)

logger = logging.getLogger(__name__)

_CATEGORY_QUESTION_TEMPLATES = {
    "wallet_bag": [
        ("What specific card, ID, or receipt is inside?", "Describe a card or item inside"),
        ("What color or material is the inner lining or zipper?", "Inner color or lining"),
    ],
    "electronics": [
        ("What is on the lock screen wallpaper or protective case?", "Describe wallpaper or case"),
        ("Are there any specific stickers, scratches, or engraved initials?", "Unique mark or scratch"),
    ],
    "keys": [
        ("How many keys are on the ring and what keychain is attached?", "Number of keys & keychain"),
        ("Which vehicle or lock brand is printed on the main key?", "Brand or label on key"),
    ],
    "documents": [
        ("What is the full name or last 3 characters of the ID number?", "Name or last 3 digits"),
        ("Is the document inside a sleeve or holder, and what color?", "Sleeve color or type"),
    ],
    "accessories": [
        ("Are there any engravings, charms, or clasp markings?", "Engraving or clasp detail"),
        ("What exact size or material is the item?", "Size or material"),
    ],
    "clothing": [
        ("What brand or size is printed on the inner tag?", "Brand and size on tag"),
        ("Is anything left inside any of the pockets?", "Pocket contents"),
    ],
    "pets": [
        ("What color is the collar or tag, and what name is on it?", "Collar color & tag name"),
        ("Does the pet have a specific marking, scar, or microchip?", "Unique marking"),
    ],
    "other": [
        ("Describe a specific distinguishing detail not visible in the listing.", "Distinguishing detail"),
        ("What brand, engraving, or accessory is attached to it?", "Brand or accessory"),
    ],
}


def suggest_verification_questions(
    title: str,
    category: str,
    description: str,
    finder_private_notes: str = "",
    image_url: Optional[str] = None,
) -> List[Dict[str, str]]:
    """Suggest 2-3 specific ownership verification questions using Gemini or category heuristics."""
    settings = get_settings()
    if settings.gemini_api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            prompt = (
                "You are helping a Lost & Found finder create 2 to 3 ownership verification questions "
                "so only the true owner can claim the item.\n"
                f"Item Title: {title}\n"
                f"Category: {category}\n"
                f"Public Description: {description}\n"
                f"Finder Private Notes: {finder_private_notes or 'None provided'}\n\n"
                "Return ONLY a JSON array of objects with keys 'question' and 'suggested_answer'. "
                "Do not reveal private details in the question text itself."
            )
            contents: List[Any] = [prompt]
            loaded = load_image_bytes_from_url(image_url)
            if loaded:
                img_bytes, mime_type = loaded
                contents.insert(0, types.Part.from_bytes(data=img_bytes, mime_type=mime_type))

            response = client.models.generate_content(
                model=settings.gemini_text_model,
                contents=contents,
            )
            raw = (response.text or "").strip()
            match = re.search(r"\[.*\]", raw, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                cleaned = [
                    {
                        "question": str(item.get("question", "")).strip(),
                        "suggested_answer": str(item.get("suggested_answer", "")).strip(),
                    }
                    for item in parsed
                    if item.get("question")
                ]
                if cleaned:
                    return cleaned[:3]
        except Exception as exc:
            logger.warning("Gemini question suggestion failed, using template fallback: %s", exc)

    templates = _CATEGORY_QUESTION_TEMPLATES.get(category, _CATEGORY_QUESTION_TEMPLATES["other"])
    results = []
    for idx, (question, hint) in enumerate(templates):
        suggested = finder_private_notes.strip() if idx == 0 and finder_private_notes.strip() else hint
        results.append({"question": question, "suggested_answer": suggested})
    return results


def _token_overlap(a: str, b: str) -> float:
    tokens_a = set(re.findall(r"[a-z0-9]{2,}", a.lower()))
    tokens_b = set(re.findall(r"[a-z0-9]{2,}", b.lower()))
    if not tokens_a or not tokens_b:
        return 0.0
    intersection = len(tokens_a & tokens_b)
    union = len(tokens_a | tokens_b)
    return intersection / union if union else 0.0


def evaluate_claim_answers(
    questions_with_expected: List[Dict[str, str]],
    submitted_answers: List[Dict[str, str]],
    finder_private_notes: str = "",
) -> Tuple[float, str]:
    """Semantically evaluate claimant answers against hidden ground truth."""
    answer_map = {item["id"]: (item.get("answer") or "").strip() for item in submitted_answers}

    if not questions_with_expected:
        # Evaluate free-form proof against finder's private notes if available
        free_answer = " ".join(v for v in answer_map.values() if v).strip()
        if not free_answer:
            return 0.0, "No ownership proof details were provided."
        if finder_private_notes.strip():
            emb_sim = cosine_similarity(
                generate_text_embedding(free_answer),
                generate_text_embedding(finder_private_notes),
            )
            overlap = _token_overlap(free_answer, finder_private_notes)
            score = round(min(1.0, 0.7 * emb_sim + 0.3 * overlap), 4)
            return score, f"Compared proof against finder's private notes (similarity {int(score * 100)}%)."
        return 0.5, "No pre-set security questions; awaiting manual finder review."

    settings = get_settings()
    if settings.gemini_api_key:
        try:
            from google import genai

            client = genai.Client(api_key=settings.gemini_api_key)
            qa_pairs = [
                {
                    "question": q["question"],
                    "expected_answer": q.get("expectedAnswer", ""),
                    "claimant_answer": answer_map.get(q["id"], ""),
                }
                for q in questions_with_expected
            ]
            prompt = (
                "Evaluate whether the claimant's answers match the finder's expected answers "
                "semantically (allow phrasing differences or synonyms, penalize wrong/missing details).\n"
                f"Finder Private Notes: {finder_private_notes or 'None'}\n"
                f"QA Pairs: {json.dumps(qa_pairs)}\n\n"
                "Respond ONLY as JSON: {\"confidence\": <float 0.0 to 1.0>, \"reasoning\": \"<1-2 sentence explanation>\"}"
            )
            response = client.models.generate_content(
                model=settings.gemini_text_model,
                contents=prompt,
            )
            raw = (response.text or "").strip()
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                conf = max(0.0, min(1.0, float(parsed.get("confidence", 0.5))))
                reasoning = str(parsed.get("reasoning", "")).strip()
                if reasoning:
                    return round(conf, 4), reasoning
        except Exception as exc:
            logger.warning("Gemini answer evaluation failed, using local semantic fallback: %s", exc)

    # Local semantic + token overlap fallback
    per_q_scores: List[float] = []
    for q in questions_with_expected:
        expected = (q.get("expectedAnswer") or "").strip()
        given = answer_map.get(q["id"], "")
        if not given:
            per_q_scores.append(0.0)
            continue
        if not expected:
            per_q_scores.append(0.5)
            continue
        if expected.lower() == given.lower() or expected.lower() in given.lower():
            per_q_scores.append(1.0)
            continue

        emb_sim = cosine_similarity(
            generate_text_embedding(expected),
            generate_text_embedding(given),
        )
        overlap = _token_overlap(expected, given)
        per_q_scores.append(min(1.0, 0.65 * emb_sim + 0.35 * overlap))

    avg_score = round(sum(per_q_scores) / len(per_q_scores), 4) if per_q_scores else 0.0
    pct = int(round(avg_score * 100))
    reasoning = (
        f"Evaluated {len(questions_with_expected)} verification question(s): "
        f"overall semantic match {pct}%."
    )
    return avg_score, reasoning
