import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app


class NotificationsRoutesTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.routers.notifications.get_firestore_client")
    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_mark_read_forbids_other_user_notification(
        self, _mock_status, mock_verify, mock_firestore
    ):
        mock_verify.return_value = {"uid": "user-A"}
        snap = MagicMock()
        snap.exists = True
        snap.to_dict.return_value = {
            "userId": "user-B",
            "type": "potential_match",
            "title": "Match",
            "message": "Found match",
            "read": False,
            "createdAt": datetime.now(timezone.utc),
        }
        mock_db = MagicMock()
        mock_db.collection.return_value.document.return_value.get.return_value = snap
        mock_firestore.return_value = mock_db

        res = self.client.patch(
            "/api/notifications/n1/read",
            headers={"Authorization": "Bearer valid"},
        )
        self.assertEqual(res.status_code, 403)

    @patch("app.routers.notifications.get_firestore_client")
    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_mark_all_read_updates_unread_count(
        self, _mock_status, mock_verify, mock_firestore
    ):
        mock_verify.return_value = {"uid": "user-A"}
        s1 = MagicMock(id="n1")
        s1.to_dict.return_value = {"userId": "user-A", "read": False}
        s2 = MagicMock(id="n2")
        s2.to_dict.return_value = {"userId": "user-A", "read": True}

        col = MagicMock()
        col.where.return_value.stream.return_value = [s1, s2]
        mock_db = MagicMock()
        mock_db.collection.return_value = col
        mock_firestore.return_value = mock_db

        res = self.client.post(
            "/api/notifications/read-all",
            headers={"Authorization": "Bearer valid"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["updated"], 1)


if __name__ == "__main__":
    unittest.main()
