import unittest
from datetime import date
from unittest.mock import patch

import enviar_prueba_5 as extra


class ExtraBatchTests(unittest.TestCase):
    def test_counts_only_test_sends_from_today(self):
        registry = {
            "enviados": {
                "1": {"fecha": date.today().isoformat(), "status": "sent_test"},
                "2": {"fecha": date.today().isoformat(), "status": "sent"},
                "3": {"fecha": "2026-06-18", "status": "sent_test"},
            }
        }

        self.assertEqual(extra.sent_test_today(registry), 1)

    @patch("enviar_prueba_5.sent_test_today", side_effect=[2, 5])
    @patch("enviar_prueba_5.sender.enviar_tanda")
    def test_resumes_only_missing_test_messages(self, send, _count):
        code = extra.main()

        self.assertEqual(code, 0)
        send.assert_called_once_with(
            "enviar",
            3,
            count_toward_daily=False,
        )


if __name__ == "__main__":
    unittest.main()
