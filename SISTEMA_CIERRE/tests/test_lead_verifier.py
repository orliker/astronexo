import unittest
from unittest.mock import patch

from lead_verifier import classify_web, extract_conversion_signals
import verificar_web


class LeadVerifierTests(unittest.TestCase):
    def test_name_domain_guess_is_not_enough_to_confirm_official_web(self):
        result = classify_web(
            {"nombre": "La Pizza", "web": "", "email": ""},
            guessed_urls=["https://lapizza.com"],
        )

        self.assertEqual(result["web_status"], "unknown")
        self.assertLess(result["web_confidence"], 0.8)
        self.assertIn("web_no_confirmada", result["blocks"])

    def test_email_domain_and_matching_title_confirm_official_web(self):
        result = classify_web(
            {"nombre": "Clínica Norte", "email": "contacto@ejemplo.com"},
            fetched={
                "https://clinicanorte.es": {
                    "ok": True,
                    "title": "Clínica Norte | Salud",
                    "mobile": True,
                    "slow": False,
                }
            },
        )

        self.assertEqual(result["web_status"], "good")
        self.assertGreaterEqual(result["web_confidence"], 0.8)
        self.assertEqual(result["web_url_verified"], "https://clinicanorte.es")

    def test_explicit_broken_web_is_classified_as_broken(self):
        result = classify_web(
            {"nombre": "Hotel Sol", "web": "https://hotelsol.es"},
            fetched={
                "https://hotelsol.es": {
                    "ok": False,
                    "title": "",
                    "failure_confirmed": True,
                }
            },
        )

        self.assertEqual(result["web_status"], "broken")
        self.assertGreaterEqual(result["web_confidence"], 0.8)

    def test_single_transient_failure_does_not_claim_broken_web(self):
        result = classify_web(
            {"nombre": "Hotel Sol", "web": "https://hotelsol.es"},
            fetched={"https://hotelsol.es": {"ok": False, "title": ""}},
        )

        self.assertEqual(result["web_status"], "unknown")
        self.assertIn("web_no_confirmada", result["blocks"])
        self.assertTrue(
            any("web_error_temporal" in item for item in result["evidence"])
        )

    def test_completed_search_without_match_can_confirm_no_web(self):
        result = classify_web(
            {"nombre": "Bar Pequeño", "ciudad": "Madrid"},
            fetched={},
            search_completed=True,
        )

        self.assertEqual(result["web_status"], "none")
        self.assertGreaterEqual(result["web_confidence"], 0.8)

    def test_matching_domain_with_nonmatching_identity_is_blocked(self):
        result = classify_web(
            {"nombre": "Clínica Norte", "email": "contacto@ejemplo.com"},
            fetched={
                "https://clinicanorte.es": {
                    "ok": True,
                    "title": "Tienda de bicicletas",
                    "mobile": True,
                }
            },
        )

        self.assertEqual(result["web_status"], "unknown")
        self.assertIn("web_identidad_contradictoria", result["blocks"])

    @patch("lead_verifier.fetch_web")
    def test_email_domain_is_not_returned_when_identity_does_not_match(self, fetch_web):
        fetch_web.return_value = {
            "ok": True,
            "title": "Tienda de bicicletas",
            "mobile": True,
            "slow": False,
            "url": "https://clinicanorte.es",
        }
        verificar_web._cache.clear()

        result = verificar_web.tiene_web_real(
            "Clínica Norte",
            "contacto@ejemplo.com",
            "Madrid",
        )

        self.assertIsNone(result)

    def test_extract_conversion_signals_detects_booking_and_whatsapp_links(self):
        signals = extract_conversion_signals(
            '<a href="https://wa.me/34611111111">WhatsApp</a>'
            '<a href="https://calendly.com/clinica/cita">Reservar cita</a>'
        )

        self.assertTrue(signals["has_whatsapp_link"])
        self.assertTrue(signals["has_booking_flow"])

    def test_extract_conversion_signals_marks_plain_contact_page_without_booking(self):
        signals = extract_conversion_signals(
            '<html><a href="/contacto">Contacto</a><p>Nuestros servicios</p></html>'
        )

        self.assertFalse(signals["has_whatsapp_link"])
        self.assertFalse(signals["has_booking_flow"])


if __name__ == "__main__":
    unittest.main()
