import unittest
from datetime import datetime, timedelta, timezone

from app.services.matching import (
    compute_time_score,
    haversine_km,
    score_item_pair,
)


class MatchingEngineTests(unittest.TestCase):
    def test_haversine_distance_accuracy(self):
        # Approx 1.1 km apart in central Bengaluru
        dist = haversine_km(12.9716, 77.5946, 12.9816, 77.5946)
        self.assertAlmostEqual(dist, 1.11, delta=0.1)

    def test_time_score_rewards_causal_timeline_and_penalizes_impossible_order(self):
        lost_time = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        found_after = lost_time + timedelta(hours=3)
        found_way_before = lost_time - timedelta(days=5)

        score_after, delta_after = compute_time_score(lost_time, found_after)
        score_before, delta_before = compute_time_score(lost_time, found_way_before)

        self.assertGreater(score_after, 0.9)
        self.assertEqual(delta_after, 3.0)
        self.assertLess(score_before, 0.1)
        self.assertEqual(delta_before, -120.0)

    def test_score_item_pair_ranks_matching_item_above_unrelated_item(self):
        t0 = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
        lost_wallet = {
            "type": "lost",
            "title": "Black Leather Bifold Wallet",
            "category": "wallet_bag",
            "description": "Lost my black leather bifold wallet near central library entrance.",
            "aiTags": ["black", "leather", "wallet"],
            "location": {"lat": 12.9716, "lng": 77.5946, "address": "Central Library"},
            "eventTimestamp": t0,
        }
        found_wallet = {
            "type": "found",
            "title": "Black Leather Wallet",
            "category": "wallet_bag",
            "description": "Found a black leather wallet on a bench outside Central Library.",
            "aiTags": ["black", "leather", "wallet"],
            "location": {"lat": 12.9720, "lng": 77.5950, "address": "Library Gate"},
            "eventTimestamp": t0 + timedelta(hours=2),
        }
        unrelated_keys = {
            "type": "found",
            "title": "Silver Honda Car Keys",
            "category": "keys",
            "description": "Found silver car key fob with red lanyard in parking lot.",
            "aiTags": ["silver", "keys", "honda"],
            "location": {"lat": 13.1000, "lng": 77.7000, "address": "Airport Road"},
            "eventTimestamp": t0 - timedelta(days=3),
        }

        good_match = score_item_pair(lost_wallet, found_wallet)
        bad_match = score_item_pair(lost_wallet, unrelated_keys)

        self.assertGreater(good_match["scores"]["total"], 0.75)
        self.assertLess(bad_match["scores"]["total"], 0.25)
        self.assertGreater(good_match["scores"]["text"], bad_match["scores"]["text"])
        self.assertGreater(good_match["scores"]["location"], bad_match["scores"]["location"])


if __name__ == "__main__":
    unittest.main()
