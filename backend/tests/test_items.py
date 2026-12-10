import io
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


class ItemsRoutesTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def _auth_headers(self):
        return {"Authorization": "Bearer valid-token"}

    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_upload_image_returns_url_and_tags(self, _mock_status, mock_verify):
        mock_verify.return_value = {"uid": "u1", "email": "a@b.com", "name": "Alex"}

        buf = io.BytesIO()
        Image.new("RGB", (64, 64), color=(20, 45, 160)).save(buf, format="PNG")
        buf.seek(0)

        res = self.client.post(
            "/api/items/upload-image",
            files={"file": ("wallet.png", buf, "image/png")},
            headers=self._auth_headers(),
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["image_url"].startswith("/uploads/items/"))
        self.assertTrue(len(body["suggested_tags"]) >= 1)

    @patch("app.routers.items.get_firestore_client")
    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_create_found_item_separates_verification_secrets(
        self, _mock_status, mock_verify, mock_firestore
    ):
        mock_verify.return_value = {"uid": "finder-1", "email": "f@b.com", "name": "Finder"}
        items_col = MagicMock()
        secrets_col = MagicMock()

        def collection_router(name):
            return items_col if name == "items" else secrets_col

        mock_db = MagicMock()
        mock_db.collection.side_effect = collection_router
        mock_firestore.return_value = mock_db

        payload = {
            "type": "found",
            "title": "Black Leather Wallet",
            "category": "wallet_bag",
            "description": "Found on a bench near the central library entrance.",
            "ai_tags": ["black", "leather", "wallet"],
            "location": {"lat": 12.9716, "lng": 77.5946, "address": "Central Library Gate"},
            "event_timestamp": datetime.now(timezone.utc).isoformat(),
            "finder_private_notes": "Has a blue metro card inside",
            "verification_questions": [
                {"question": "What transit card is inside?", "expected_answer": "Blue metro card"}
            ],
        }

        res = self.client.post("/api/items", json=payload, headers=self._auth_headers())
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertTrue(data["has_verification_questions"])
        self.assertNotIn("verification_questions", data)
        self.assertNotIn("finder_private_notes", data)

        # Public item doc should NOT contain expected answers
        public_written = items_col.document.return_value.set.call_args[0][0]
        self.assertNotIn("verificationQuestions", public_written)
        self.assertNotIn("finderPrivateNotes", public_written)

        # Secrets collection MUST have received expected answers
        secret_written = secrets_col.document.return_value.set.call_args[0][0]
        self.assertEqual(secret_written["verificationQuestions"][0]["expectedAnswer"], "Blue metro card")


if __name__ == "__main__":
    unittest.main()
