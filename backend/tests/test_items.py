import io
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


def _make_png_bytes() -> io.BytesIO:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(20, 45, 160)).save(buf, format="PNG")
    buf.seek(0)
    return buf


class ItemsRoutesTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def _auth_headers(self):
        return {"Authorization": "Bearer valid-token"}

    @patch("app.services.storage.get_settings")
    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_upload_image_returns_url_and_tags(self, _mock_status, mock_verify, mock_settings):
        mock_verify.return_value = {"uid": "u1", "email": "a@b.com", "name": "Alex"}
        mock_settings.return_value = SimpleNamespace(
            storage_backend="local",
            environment="development",
            local_upload_dir="uploads",
            firebase_storage_bucket="",
        )

        res = self.client.post(
            "/api/items/upload-image",
            files={"file": ("wallet.png", _make_png_bytes(), "image/png")},
            headers=self._auth_headers(),
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["image_url"].startswith("/uploads/items/"))
        self.assertTrue(len(body["suggested_tags"]) >= 1)

    @patch("cloudinary.uploader.upload")
    @patch("app.services.storage.get_settings")
    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_upload_image_cloudinary_returns_secure_url(
        self, _mock_status, mock_verify, mock_settings, mock_cld_upload
    ):
        mock_verify.return_value = {"uid": "u1", "email": "a@b.com", "name": "Alex"}
        mock_settings.return_value = SimpleNamespace(
            storage_backend="cloudinary",
            environment="production",
            cloudinary_cloud_name="demo-cloud",
            cloudinary_api_key="demo-key",
            cloudinary_api_secret="super-secret-value",
        )
        mock_cld_upload.return_value = {
            "secure_url": "https://res.cloudinary.com/demo-cloud/image/upload/v1/lost-found-detective/items/abc.png"
        }

        res = self.client.post(
            "/api/items/upload-image",
            files={"file": ("wallet.png", _make_png_bytes(), "image/png")},
            headers=self._auth_headers(),
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(
            body["image_url"],
            "https://res.cloudinary.com/demo-cloud/image/upload/v1/lost-found-detective/items/abc.png",
        )
        self.assertNotIn("super-secret-value", res.text)
        mock_cld_upload.assert_called_once()

    @patch("app.services.storage.get_settings")
    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_upload_image_cloudinary_missing_credentials_returns_503(
        self, _mock_status, mock_verify, mock_settings
    ):
        mock_verify.return_value = {"uid": "u1", "email": "a@b.com", "name": "Alex"}
        mock_settings.return_value = SimpleNamespace(
            storage_backend="cloudinary",
            environment="production",
            cloudinary_cloud_name="",
            cloudinary_api_key="",
            cloudinary_api_secret="",
        )

        res = self.client.post(
            "/api/items/upload-image",
            files={"file": ("wallet.png", _make_png_bytes(), "image/png")},
            headers=self._auth_headers(),
        )
        self.assertEqual(res.status_code, 503)
        self.assertIn("Cloudinary credentials", res.json()["detail"])

    @patch("cloudinary.uploader.upload")
    @patch("app.services.storage.get_settings")
    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_upload_image_cloudinary_failure_returns_502_without_leaking_secrets(
        self, _mock_status, mock_verify, mock_settings, mock_cld_upload
    ):
        mock_verify.return_value = {"uid": "u1", "email": "a@b.com", "name": "Alex"}
        mock_settings.return_value = SimpleNamespace(
            storage_backend="cloudinary",
            environment="production",
            cloudinary_cloud_name="demo-cloud",
            cloudinary_api_key="demo-key",
            cloudinary_api_secret="super-secret-value",
        )
        mock_cld_upload.side_effect = RuntimeError("Upstream error with super-secret-value")

        res = self.client.post(
            "/api/items/upload-image",
            files={"file": ("wallet.png", _make_png_bytes(), "image/png")},
            headers=self._auth_headers(),
        )
        self.assertEqual(res.status_code, 502)
        self.assertEqual(res.json()["detail"], "Failed to upload image to Cloudinary.")
        self.assertNotIn("super-secret-value", res.text)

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
