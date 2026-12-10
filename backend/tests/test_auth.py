import unittest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

from app.main import app


class AuthRoutesTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_me_requires_bearer_token(self):
        res = self.client.get("/api/auth/me")
        self.assertEqual(res.status_code, 401)
        self.assertIn("Missing Bearer", res.json()["detail"])

    @patch("app.core.security.init_firebase", return_value=False)
    @patch("app.core.security.get_firebase_status", return_value={"initialized": False, "error": "missing"})
    def test_me_returns_503_when_firebase_unconfigured(self, _mock_status, _mock_init):
        res = self.client.get("/api/auth/me", headers={"Authorization": "Bearer fake-token"})
        self.assertEqual(res.status_code, 503)

    @patch("app.routers.auth.get_firestore_client")
    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_sync_creates_new_user_profile(self, _mock_status, mock_verify, mock_firestore):
        mock_verify.return_value = {
            "uid": "user-123",
            "email": "detective@example.com",
            "name": "Sherlock",
            "picture": "https://example.com/avatar.png",
            "email_verified": True,
        }
        mock_doc_ref = MagicMock()
        mock_snapshot = MagicMock()
        mock_snapshot.exists = False
        mock_doc_ref.get.return_value = mock_snapshot
        mock_db = MagicMock()
        mock_db.collection.return_value.document.return_value = mock_doc_ref
        mock_firestore.return_value = mock_db

        res = self.client.post(
            "/api/auth/sync",
            json={},
            headers={"Authorization": "Bearer valid-token"},
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["uid"], "user-123")
        self.assertEqual(body["display_name"], "Sherlock")
        self.assertTrue(body["email_verified"])
        mock_doc_ref.set.assert_called_once()

    @patch("app.routers.auth.get_firestore_client")
    @patch("app.routers.auth.is_demo_mode_active", return_value=True)
    @patch("app.core.security.is_demo_mode_active", return_value=True)
    def test_demo_login_and_me_roundtrip(self, _sec_demo, _router_demo, mock_firestore):
        mock_doc_ref = MagicMock()
        mock_snapshot = MagicMock()
        mock_snapshot.exists = False
        mock_doc_ref.get.return_value = mock_snapshot
        mock_db = MagicMock()
        mock_db.collection.return_value.document.return_value = mock_doc_ref
        mock_firestore.return_value = mock_db

        login_res = self.client.post(
            "/api/auth/demo-login",
            json={"email": "alex@demo.local", "display_name": "Alex Demo"},
        )
        self.assertEqual(login_res.status_code, 200)
        token = login_res.json()["access_token"]
        self.assertTrue(token.startswith("demo."))

        me_res = self.client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["email"], "alex@demo.local")


if __name__ == "__main__":
    unittest.main()
