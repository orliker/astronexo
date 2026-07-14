import unittest

from BANQA_METHOD_V6.banqa_method.metrics import calculate_funnel_metrics


class MetricsTests(unittest.TestCase):
    def test_calculates_outcome_rates_from_tracking_rows(self):
        rows = [
            {"sent_at": "2026-06-01", "response_at": "2026-06-02", "conversation_started": True, "call_booked": True, "proposal_sent": True, "closed_won": True, "closed_value": 500},
            {"sent_at": "2026-06-01", "response_at": "2026-06-03", "conversation_started": True, "call_booked": False, "proposal_sent": False, "closed_won": False, "closed_value": 0},
            {"sent_at": "2026-06-01", "response_at": "", "conversation_started": False, "call_booked": False, "proposal_sent": False, "closed_won": False, "closed_value": 0},
            {"sent_at": "", "response_at": "", "conversation_started": False, "call_booked": False, "proposal_sent": False, "closed_won": False, "closed_value": 0},
        ]
        metrics = calculate_funnel_metrics(rows)
        self.assertEqual(metrics["sent"], 3)
        self.assertEqual(metrics["responses"], 2)
        self.assertEqual(metrics["calls"], 1)
        self.assertEqual(metrics["closed_won"], 1)
        self.assertEqual(metrics["closed_value"], 500.0)
        self.assertAlmostEqual(metrics["response_rate"], 2 / 3)
        self.assertAlmostEqual(metrics["close_rate"], 1 / 3)

    def test_empty_rows_return_zero_rates(self):
        metrics = calculate_funnel_metrics([])
        self.assertEqual(metrics["sent"], 0)
        self.assertEqual(metrics["response_rate"], 0.0)
        self.assertEqual(metrics["close_rate"], 0.0)


if __name__ == "__main__":
    unittest.main()
