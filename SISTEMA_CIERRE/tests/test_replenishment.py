import unittest

from replenishment import ReplenishmentDecision, decide_replenishment


class ReplenishmentTests(unittest.TestCase):
    def test_fourteen_confirmed_always_requires_more_candidates(self):
        decision = decide_replenishment(
            confirmed=14,
            sendable=0,
            source_exhausted=True,
            target=20,
            minimum=15,
        )

        self.assertTrue(decision.required)
        self.assertEqual(decision.requested, 6)
        self.assertFalse(decision.may_finish_degraded)

    def test_invalid_numbers_are_replaced_until_target_is_reachable(self):
        decision = decide_replenishment(
            confirmed=8,
            sendable=7,
            source_exhausted=False,
            target=20,
            minimum=15,
            reserve_size=5,
        )

        self.assertTrue(decision.required)
        self.assertEqual(decision.requested, 10)

    def test_enough_sendable_candidates_only_asks_for_reserve(self):
        decision = decide_replenishment(
            confirmed=8,
            sendable=15,
            source_exhausted=False,
            target=20,
            minimum=15,
            reserve_size=5,
        )

        self.assertTrue(decision.required)
        self.assertEqual(decision.requested, 2)

    def test_degraded_completion_requires_real_source_exhaustion(self):
        decision = decide_replenishment(
            confirmed=16,
            sendable=0,
            source_exhausted=True,
            target=20,
            minimum=15,
        )

        self.assertFalse(decision.required)
        self.assertTrue(decision.may_finish_degraded)

    def test_target_complete_never_replenishes(self):
        decision = decide_replenishment(
            confirmed=20,
            sendable=12,
            source_exhausted=False,
            target=20,
            minimum=15,
        )

        self.assertEqual(
            decision,
            ReplenishmentDecision(
                required=False,
                requested=0,
                may_finish_degraded=False,
                reason="target_reached",
            ),
        )


if __name__ == "__main__":
    unittest.main()
