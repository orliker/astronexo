import unittest
import tempfile
from email import policy
from email.parser import BytesParser
from pathlib import Path
from unittest.mock import patch

import email_bounce_sync
import enviar_email_directo as sender


class EmailBounceSafetyTests(unittest.TestCase):
    def test_extracts_final_recipient_from_delivery_status(self):
        raw = b"""From: Mail Delivery Subsystem <contacto@ejemplo.com>\r
Subject: Delivery Status Notification (Failure)\r
Content-Type: text/plain; charset=utf-8\r
\r
Address not found.\r
Final-Recipient: rfc822; contacto@ejemplo.com\r
Diagnostic-Code: smtp; 550 5.1.1 user unknown\r
"""
        message = BytesParser(policy=policy.default).parsebytes(raw)

        self.assertEqual(
            email_bounce_sync.failed_addresses(message),
            {"contacto@ejemplo.com"},
        )

    def test_plain_tiene_email_is_not_verification(self):
        prepared = sender.prepare_email_lead(
            {
                "nombre": "Negocio sin web",
                "email": "info@inventado.example",
                "tiene_email": True,
                "score": 100,
            }
        )

        self.assertFalse(prepared["email_verified"])
        self.assertLess(prepared["contact_confidence"], 0.8)

    def test_official_web_source_can_verify_contact_origin(self):
        prepared = sender.prepare_email_lead(
            {
                "nombre": "Negocio real",
                "email": "hola@negocio.example",
                "web": "https://negocio.example/contacto",
                "tiene_email": True,
                "score": 80,
            }
        )

        self.assertTrue(prepared["email_verified"])
        self.assertGreaterEqual(prepared["contact_confidence"], 0.8)

    def test_global_pause_is_fail_safe(self):
        with tempfile.TemporaryDirectory() as directory:
            pause = Path(directory) / "paused.flag"
            pause.write_text("paused", encoding="utf-8")
            with patch.object(sender, "EMAIL_PAUSE", pause):
                self.assertTrue(sender.email_outreach_paused())


if __name__ == "__main__":
    unittest.main()
