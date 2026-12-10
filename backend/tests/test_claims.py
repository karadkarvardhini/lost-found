import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app


class ClaimsRoutesTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.routers.claims.get_firestore_client")
    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_get_questions_never_leaks_expected_answers(
        self, _mock_status, mock_verify, mock_firestore
    ):
        mock_verify.return_value = {"uid": "owner-1", "email": "owner@example.com"}

        match_snap = MagicMock()
        match_snap.exists = True
        match_snap.to_dict.return_value = {
            "lostUserId": "owner-1",
            "foundUserId": "finder-1",
            "foundItemId": "found-99",
        }
        secret_snap = MagicMock()
        secret_snap.exists = True
        secret_snap.to_dict.return_value = {
            "verificationQuestions": [
                {
                    "id": "q_1",
                    "question": "What sticker is on the back?",
                    "expectedAnswer": "Golden Retriever",
                }
            ]
        }

        def col_router(name):
            col = MagicMock()
            if name == "matches":
                col.document.return_value.get.return_value = match_snap
            elif name == "item_secrets":
                col.document.return_value.get.return_value = secret_snap
            return col

        mock_db = MagicMock()
        mock_db.collection.side_effect = col_router
        mock_firestore.return_value = mock_db

        res = self.client.get(
            "/api/claims/match/m1/questions",
            headers={"Authorization": "Bearer valid"},
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(len(body), 1)
        self.assertEqual(body[0]["question"], "What sticker is on the back?")
        self.assertNotIn("expectedAnswer", body[0])
        self.assertNotIn("expected_answer", body[0])

    @patch("app.routers.claims.get_firestore_client")
    @patch("app.core.security.firebase_auth.verify_id_token")
    @patch("app.core.security.get_firebase_status", return_value={"initialized": True, "error": None})
    def test_claim_submission_and_finder_only_decision(
        self, _mock_status, mock_verify, mock_firestore
    ):
        # 1. Owner submits claim
        mock_verify.return_value = {"uid": "owner-1", "email": "owner@example.com", "name": "Owner"}

        match_snap = MagicMock()
        match_snap.exists = True
        match_snap.to_dict.return_value = {
            "lostItemId": "lost-1",
            "foundItemId": "found-1",
            "lostUserId": "owner-1",
            "foundUserId": "finder-1",
        }
        item_snap = MagicMock()
        item_snap.exists = True
        item_snap.to_dict.return_value = {"title": "Leather Wallet"}

        secret_snap = MagicMock()
        secret_snap.exists = True
        secret_snap.to_dict.return_value = {
            "finderPrivateNotes": "Has a blue metro card",
            "verificationQuestions": [
                {
                    "id": "q_1",
                    "question": "What card is inside?",
                    "expectedAnswer": "Blue metro card",
                }
            ],
        }

        claims_col = MagicMock()
        mock_db = MagicMock()

        def col_router(name):
            if name == "matches":
                c = MagicMock()
                c.document.return_value.get.return_value = match_snap
                return c
            if name == "items":
                c = MagicMock()
                c.document.return_value.get.return_value = item_snap
                return c
            if name == "item_secrets":
                c = MagicMock()
                c.document.return_value.get.return_value = secret_snap
                return c
            if name == "claims":
                return claims_col
            return MagicMock()

        mock_db.collection.side_effect = col_router
        mock_firestore.return_value = mock_db

        res = self.client.post(
            "/api/claims",
            json={
                "match_id": "m1",
                "answers": [{"id": "q_1", "answer": "A blue metro card"}],
            },
            headers={"Authorization": "Bearer valid"},
        )
        self.assertEqual(res.status_code, 201)
        claim = res.json()
        self.assertEqual(claim["ai_confidence"], 1.0)
        self.assertEqual(claim["status"], "pending_review")
        self.assertIsNone(claim["handoff_contact"])

        # 2. Claimant cannot approve their own claim (403)
        claim_snap = MagicMock()
        claim_snap.exists = True
        claim_snap.to_dict.return_value = {
            "matchId": "m1",
            "lostItemId": "lost-1",
            "foundItemId": "found-1",
            "lostItemTitle": "Leather Wallet",
            "foundItemTitle": "Leather Wallet",
            "claimantId": "owner-1",
            "finderId": "finder-1",
            "questions": [{"id": "q_1", "question": "What card is inside?"}],
            "submittedAnswers": [{"id": "q_1", "answer": "A blue metro card"}],
            "aiConfidence": 1.0,
            "aiReasoning": "Matched",
            "status": "pending_review",
            "createdAt": datetime.now(timezone.utc),
        }
        claims_col.document.return_value.get.return_value = claim_snap

        forbidden_res = self.client.post(
            f"/api/claims/{claim['id']}/decision",
            json={"decision": "approved"},
            headers={"Authorization": "Bearer valid"},
        )
        self.assertEqual(forbidden_res.status_code, 403)

        # 3. Finder approves claim -> handoff contact revealed
        mock_verify.return_value = {"uid": "finder-1", "email": "finder@example.com", "name": "Finder"}
        approved_res = self.client.post(
            f"/api/claims/{claim['id']}/decision",
            json={"decision": "approved", "handoff_note": "Meet at Library Security Desk"},
            headers={"Authorization": "Bearer valid"},
        )
        self.assertEqual(approved_res.status_code, 200)
        approved_body = approved_res.json()
        self.assertEqual(approved_body["status"], "approved")
        self.assertEqual(approved_body["handoff_contact"], "finder@example.com")
        self.assertEqual(approved_body["handoff_note"], "Meet at Library Security Desk")


if __name__ == "__main__":
    unittest.main()
