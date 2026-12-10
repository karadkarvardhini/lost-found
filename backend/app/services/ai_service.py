import hashlib
import io
import json
import logging
import math
import re
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.request import urlopen

import numpy as np
from PIL import Image

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "have", "been",
    "was", "were", "near", "around", "lost", "found", "item", "very", "some",
}

_BASIC_COLOR_PALETTE = {
    "black": (25, 25, 25),
    "white": (240, 240, 240),
    "gray": (128, 128, 128),
    "red": (200, 45, 45),
    "blue": (45, 95, 200),
    "navy": (25, 45, 100),
    "green": (45, 150, 75),
    "yellow": (220, 190, 45),
    "orange": (225, 120, 35),
    "brown": (120, 75, 45),
    "pink": (220, 120, 165),
    "purple": (130, 65, 175),
}


def _l2_normalize(vec: np.ndarray) -> List[float]:
    norm = float(np.linalg.norm(vec))
    if norm <= 1e-12:
        return [0.0] * len(vec)
    return (vec / norm).astype(float).tolist()


def cosine_similarity(vec_a: Optional[List[float]], vec_b: Optional[List[float]]) -> float:
    """Compute cosine similarity clamped to [0.0, 1.0]."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom <= 1e-12:
        return 0.0
    sim = float(np.dot(a, b) / denom)
    return max(0.0, min(1.0, sim))


def _detect_dominant_color_tag(image_bytes: bytes) -> Optional[str]:
    """Compute a lightweight dominant color name from resized image pixels."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            rgb = img.convert("RGB").resize((32, 32))
            pixels = list(
                rgb.get_flattened_data() if hasattr(rgb, "get_flattened_data") else rgb.getdata()
            )
            r = sum(p[0] for p in pixels) / len(pixels)
            g = sum(p[1] for p in pixels) / len(pixels)
            b = sum(p[2] for p in pixels) / len(pixels)

        best_name = None
        best_dist = float("inf")
        for name, (cr, cg, cb) in _BASIC_COLOR_PALETTE.items():
            dist = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
            if dist < best_dist:
                best_dist = dist
                best_name = name
        return best_name
    except Exception:
        return None


def _heuristic_tags(
    title: str = "", description: str = "", image_bytes: Optional[bytes] = None
) -> List[str]:
    tags: List[str] = []
    if image_bytes:
        color = _detect_dominant_color_tag(image_bytes)
        if color:
            tags.append(color)

    tokens = re.findall(r"[a-zA-Z0-9]{3,}", f"{title} {description}".lower())
    for tok in tokens:
        if tok not in _STOP_WORDS and tok not in tags:
            tags.append(tok)
        if len(tags) >= 6:
            break
    return tags


def extract_image_tags(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    title: str = "",
    description: str = "",
) -> List[str]:
    """Extract descriptive visual tags using Gemini Vision when configured, else Pillow/text fallback."""
    settings = get_settings()
    if settings.gemini_api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            prompt = (
                "Analyze this lost-or-found item image and return 4 to 6 short lowercase descriptive tags "
                "(object type, dominant color, material, brand/style if visible). "
                "Respond ONLY as a JSON array of strings, e.g. [\"black\", \"leather\", \"wallet\"]."
            )
            response = client.models.generate_content(
                model=settings.gemini_text_model,
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                    prompt,
                ],
            )
            raw_text = (response.text or "").strip()
            match = re.search(r"\[.*\]", raw_text, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                cleaned = [str(t).strip().lower() for t in parsed if str(t).strip()]
                if cleaned:
                    return cleaned[:8]
        except Exception as exc:
            logger.warning("Gemini image tagging failed, using fallback: %s", exc)

    return _heuristic_tags(title=title, description=description, image_bytes=image_bytes)


def _hashed_text_embedding(text: str, dims: int = 256) -> List[float]:
    """Deterministic local n-gram + word token feature-hashing vector."""
    vec = np.zeros(dims, dtype=np.float32)
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    words = [w for w in cleaned.split() if len(w) >= 2 and w not in _STOP_WORDS]

    for word in words:
        idx = int(hashlib.md5(f"w:{word}".encode("utf-8")).hexdigest(), 16) % dims
        vec[idx] += 2.0
        if len(word) >= 3:
            for i in range(len(word) - 2):
                tri = word[i : i + 3]
                t_idx = int(hashlib.md5(f"t:{tri}".encode("utf-8")).hexdigest(), 16) % dims
                vec[t_idx] += 0.5

    return _l2_normalize(vec)


def generate_text_embedding(text: str) -> List[float]:
    """Generate a semantic text embedding using Gemini when configured, else local hashing."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []

    settings = get_settings()
    if settings.gemini_api_key:
        try:
            from google import genai

            client = genai.Client(api_key=settings.gemini_api_key)
            result = client.models.embed_content(
                model=settings.gemini_embedding_model,
                contents=cleaned,
            )
            values = result.embeddings[0].values
            if values:
                return _l2_normalize(np.asarray(values, dtype=np.float32))
        except Exception as exc:
            logger.warning("Gemini text embedding failed, using local fallback: %s", exc)

    return _hashed_text_embedding(cleaned)


def _compute_color_histogram(image_bytes: bytes) -> List[float]:
    """Compute a 64-bin (4x4x4) RGB color histogram vector using Pillow."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            rgb = img.convert("RGB").resize((64, 64))
            pixels = list(
                rgb.get_flattened_data() if hasattr(rgb, "get_flattened_data") else rgb.getdata()
            )
            hist = np.zeros(64, dtype=np.float32)
            for r, g, b in pixels:
                bin_idx = (r // 64) * 16 + (g // 64) * 4 + (b // 64)
                hist[bin_idx] += 1.0
            return _l2_normalize(hist)
    except Exception:
        return []


def generate_image_embedding(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
) -> Tuple[List[float], str]:
    """Generate a visual embedding vector and concise visual summary for an item image."""
    settings = get_settings()
    visual_summary = ""

    if settings.gemini_api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            prompt = (
                "Describe the object in this photo concisely in 1-2 sentences, focusing on item type, "
                "colors, material, brand, shape, and any visible markings or accessories."
            )
            response = client.models.generate_content(
                model=settings.gemini_text_model,
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                    prompt,
                ],
            )
            visual_summary = (response.text or "").strip()
            if visual_summary:
                emb = generate_text_embedding(visual_summary)
                if emb:
                    return emb, visual_summary
        except Exception as exc:
            logger.warning("Gemini visual summary embedding failed, using histogram fallback: %s", exc)

    # Local fallback: 64-bin RGB color histogram + dominant color label
    color_tag = _detect_dominant_color_tag(image_bytes)
    if color_tag and not visual_summary:
        visual_summary = f"Dominant color: {color_tag}"
    return _compute_color_histogram(image_bytes), visual_summary


def load_image_bytes_from_url(image_url: Optional[str]) -> Optional[Tuple[bytes, str]]:
    """Load image bytes from local /uploads path or remote URL."""
    if not image_url:
        return None

    settings = get_settings()
    if image_url.startswith("/uploads/"):
        rel_path = image_url.lstrip("/")
        backend_root = Path(__file__).resolve().parents[2]
        local_path = backend_root / rel_path
        if local_path.exists():
            ext = local_path.suffix.lower()
            mime_map = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".webp": "image/webp",
                ".gif": "image/gif",
            }
            return local_path.read_bytes(), mime_map.get(ext, "image/jpeg")
        return None

    if image_url.startswith("http://") or image_url.startswith("https://"):
        try:
            with urlopen(image_url, timeout=5) as resp:
                data = resp.read()
                mime = resp.headers.get_content_type() or "image/jpeg"
                return data, mime
        except Exception as exc:
            logger.warning("Failed to fetch remote image %s: %s", image_url, exc)
            return None

    return None
