import tempfile
import threading
import unittest
from pathlib import Path

from campaign_store import CampaignStore, InvalidTransition


class CampaignStoreTests(unittest.TestCase):
    def test_get_or_create_reuses_daily_campaign(self):
        first = self.store.get_or_create_campaign("2026-06-18", target=20, minimum=15)
        second = self.store.get_or_create_campaign("2026-06-18", target=20, minimum=15)

        self.assertEqual(first, second)

    def test_concurrent_get_or_create_produces_one_daily_campaign(self):
        ids = []

        def create():
            store = CampaignStore(self.db_path)
            try:
                ids.append(store.get_or_create_campaign("2026-06-20"))
            finally:
                store.close()

        threads = [threading.Thread(target=create) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(len(set(ids)), 1)

    def test_candidate_can_be_loaded_by_phone(self):
        campaign = self.store.create_campaign("2026-06-18")
        candidate_id = self.store.upsert_candidate(
            campaign,
            {"nombre": "Hotel Norte", "telefono": "34611111111"},
        )

        candidate = self.store.candidate_by_phone(campaign, "34611111111")

        self.assertEqual(candidate["id"], candidate_id)
        self.assertEqual(candidate["state"], "approved")

    def test_candidate_ranking_prefers_closing_score(self):
        campaign = self.store.create_campaign("2026-06-21")
        candidate_id = self.store.upsert_candidate(
            campaign,
            {
                "nombre": "Clinica Norte",
                "telefono": "34611111111",
                "probability_score": 95,
                "closing_score": 72,
            },
        )

        candidate = self.store.candidate_by_phone(campaign, "34611111111")

        self.assertEqual(candidate["id"], candidate_id)
        self.assertEqual(candidate["ranking_score"], 72)

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.directory.name) / "campaigns.db"
        self.store = CampaignStore(self.db_path)

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def test_campaign_defaults_to_target_20_and_minimum_15(self):
        campaign_id = self.store.create_campaign("2026-06-19")

        summary = self.store.campaign_summary(campaign_id)

        self.assertEqual(summary["target"], 20)
        self.assertEqual(summary["minimum"], 15)
        self.assertEqual(summary["status"], "prepared")

    def test_same_phone_is_unique_inside_campaign(self):
        campaign_id = self.store.create_campaign("2026-06-19")
        first = self.store.upsert_candidate(
            campaign_id,
            {"nombre": "Lead A", "telefono": "+34 611 111 111", "ranking_score": 80},
        )
        second = self.store.upsert_candidate(
            campaign_id,
            {"nombre": "Lead B", "telefono": "34611111111", "ranking_score": 90},
        )

        self.assertEqual(first, second)
        self.assertEqual(self.store.campaign_summary(campaign_id)["candidates"], 1)

    def test_transition_requires_expected_current_state(self):
        campaign_id = self.store.create_campaign("2026-06-19")
        candidate_id = self.store.upsert_candidate(
            campaign_id,
            {"nombre": "Lead A", "telefono": "34611111111"},
        )

        self.assertTrue(
            self.store.transition(candidate_id, "approved", "reserved")
        )
        self.assertFalse(
            self.store.transition(candidate_id, "approved", "reserved")
        )

        with self.assertRaises(InvalidTransition):
            self.store.transition(candidate_id, "reserved", "confirmed")

    def test_only_one_thread_can_reserve_candidate(self):
        campaign_id = self.store.create_campaign("2026-06-19")
        candidate_id = self.store.upsert_candidate(
            campaign_id,
            {"nombre": "Lead A", "telefono": "34611111111"},
        )
        results = []

        def reserve():
            worker_store = CampaignStore(self.db_path)
            try:
                results.append(
                    worker_store.transition(candidate_id, "approved", "reserved")
                )
            finally:
                worker_store.close()

        threads = [threading.Thread(target=reserve) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(sorted(results), [False, True])

    def test_confirmed_count_is_derived_from_candidate_states(self):
        campaign_id = self.store.create_campaign("2026-06-19")
        for index in range(3):
            candidate_id = self.store.upsert_candidate(
                campaign_id,
                {
                    "nombre": f"Lead {index}",
                    "telefono": f"346111111{index:02d}",
                },
            )
            self.store.transition(candidate_id, "approved", "reserved")
            self.store.transition(candidate_id, "reserved", "browser_opened")
            self.store.transition(candidate_id, "browser_opened", "submitted")
            self.store.transition(candidate_id, "submitted", "confirmed")

        summary = self.store.campaign_summary(campaign_id)

        self.assertEqual(summary["confirmed"], 3)
        self.assertEqual(summary["remaining_to_target"], 17)
        self.assertEqual(summary["remaining_to_minimum"], 12)


if __name__ == "__main__":
    unittest.main()
