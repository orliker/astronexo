import tempfile
import json
import os
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import enviar_email_directo as email_sender
import orquestador
from run_result import parse_result


class EmailDailyQuotaTests(unittest.TestCase):
    def test_daily_email_goal_is_reenabled_for_multichannel(self):
        # Production may temporarily use a smaller canary quota after bounces.
        configured = int(os.environ.get("ASTRONEXO_EMAILS_DIA", "60"))
        self.assertEqual(orquestador.EMAILS_DIA, configured)
        self.assertEqual(email_sender.TOPE_DIA, configured)
        self.assertTrue(orquestador.EMAIL_REQUIRES_LIVE_AI)

    def test_orchestrator_checks_the_actual_copy_provider(self):
        with patch.object(orquestador.ai_team, "gemini_configured", return_value=True):
            self.assertTrue(orquestador.ia_ok())
        with patch.object(orquestador.ai_team, "gemini_configured", return_value=False):
            self.assertFalse(orquestador.ia_ok())

    def test_sent_today_counts_only_current_date(self):
        today = date.today().isoformat()
        registry = {
            "contacto@ejemplo.com": {"fecha": today},
            "contacto@ejemplo.com": {"fecha": today},
            "contacto@ejemplo.com": {"fecha": "2026-06-18"},
        }

        self.assertEqual(email_sender.sent_today(registry), 2)

    def test_market_quota_counts_only_that_market(self):
        today = date.today().isoformat()
        market_today = email_sender.market_strategy.market_date("ES")
        intl_market_today = email_sender.market_strategy.market_date("US")
        registry = {
            "contacto@ejemplo.com": {"fecha": today, "market_date": market_today, "status": "sent", "market_group": "local", "country": "ES"},
            "contacto@ejemplo.com": {"fecha": today, "market_date": intl_market_today, "status": "sent", "market_group": "international", "country": "US"},
            "contacto@ejemplo.com": {"fecha": "2026-06-18", "market_date": "2026-06-18", "status": "sent", "market_group": "local", "country": "ES"},
        }

        self.assertEqual(email_sender.sent_today_by_market("local", registry), 1)
        self.assertEqual(email_sender.sent_today_by_market("international", registry), 1)

    def test_quota_resumes_only_remaining_emails(self):
        tope = email_sender.TOPE_DIA
        self.assertEqual(email_sender.remaining_daily_quota(tope, already_sent=10), tope - 10)
        self.assertEqual(email_sender.remaining_daily_quota(tope, already_sent=tope), 0)

    def test_structured_result_requires_all_daily(self):
        tope = email_sender.TOPE_DIA
        partial = email_sender.build_run_result(confirmed=tope - 1, remaining=20)
        complete = email_sender.build_run_result(confirmed=tope, remaining=0)

        self.assertFalse(partial.is_complete())
        self.assertTrue(complete.is_complete())

    def test_exhausted_pool_does_not_complete_below_daily_goal(self):
        result = email_sender.build_run_result(confirmed=3, remaining=0)
        self.assertFalse(result.is_complete())
        self.assertEqual(result.reason_code, "candidate_pool_exhausted")

    def test_reserved_email_does_not_count_as_sent(self):
        today = date.today().isoformat()
        registry = {
            "contacto@ejemplo.com": {"fecha": today, "status": "reserved"},
            "contacto@ejemplo.com": {"fecha": today, "status": "sent"},
        }

        self.assertEqual(email_sender.sent_today(registry), 1)

    def test_email_is_reserved_before_smtp(self):
        with tempfile.TemporaryDirectory() as directory:
            registry = Path(directory) / "emails.json"
            registry.write_text("{}", encoding="utf-8")
            with patch.object(email_sender, "ENVIADOS", registry):
                self.assertTrue(
                    email_sender.reserve_email("contacto@ejemplo.com", "Lead")
                )
                self.assertFalse(
                    email_sender.reserve_email("contacto@ejemplo.com", "Lead")
                )

            stored = __import__("json").loads(registry.read_text(encoding="utf-8"))
            self.assertEqual(stored["contacto@ejemplo.com"]["status"], "reserved")

    def test_local_and_international_reserves_are_combined(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            local = root / "local.json"
            international = root / "international.json"
            local.write_text(json.dumps({"leads": [{"nombre": "Local"}]}), encoding="utf-8")
            international.write_text(json.dumps([{"nombre": "International"}]), encoding="utf-8")

            leads = email_sender.load_candidate_reserves(local, [international])

            self.assertEqual([lead["nombre"] for lead in leads], ["Local", "International"])


if __name__ == "__main__":
    unittest.main()
