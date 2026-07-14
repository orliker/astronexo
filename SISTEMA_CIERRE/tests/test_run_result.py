import unittest

from run_result import RunResult


class RunResultTests(unittest.TestCase):
    def test_one_of_twenty_is_partial(self):
        result = RunResult(
            status="partial",
            target=20,
            minimum=15,
            confirmed=1,
            terminal=1,
            remaining=39,
        )

        self.assertFalse(result.is_complete())

    def test_fourteen_of_twenty_is_never_complete(self):
        result = RunResult(
            status="partial",
            target=20,
            minimum=15,
            confirmed=14,
            terminal=25,
            remaining=0,
        )

        self.assertFalse(result.is_complete())

    def test_fifteen_can_complete_degraded_only_when_pool_is_exhausted(self):
        exhausted = RunResult(
            status="completed_degraded",
            target=20,
            minimum=15,
            confirmed=15,
            terminal=40,
            remaining=0,
            reason_code="candidate_pool_exhausted",
        )
        more_available = RunResult(
            status="completed_degraded",
            target=20,
            minimum=15,
            confirmed=15,
            terminal=20,
            remaining=20,
            reason_code="candidate_pool_exhausted",
        )

        self.assertTrue(exhausted.is_complete())
        self.assertFalse(more_available.is_complete())

    def test_twenty_confirmed_is_complete(self):
        result = RunResult(
            status="completed",
            target=20,
            minimum=15,
            confirmed=20,
            terminal=20,
            remaining=20,
        )

        self.assertTrue(result.is_complete())

    def test_json_round_trip(self):
        result = RunResult(
            status="blocked",
            target=20,
            minimum=15,
            confirmed=0,
            terminal=0,
            remaining=40,
            reason_code="whatsapp_session_missing",
        )

        self.assertEqual(RunResult.from_json(result.to_json()), result)


if __name__ == "__main__":
    unittest.main()
