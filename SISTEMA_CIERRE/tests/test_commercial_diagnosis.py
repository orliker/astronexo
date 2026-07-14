# -*- coding: utf-8 -*-

import unittest

from commercial_diagnosis import diagnose_commercial_need


class CommercialDiagnosisTests(unittest.TestCase):
    def test_restaurant_without_web_gets_local_capture_offer(self):
        # Restaurantes RE-INCLUIDOS (decisión del usuario): sin web reciben captación
        # local (landing + visibilidad), ya no no_target.
        diagnosis = diagnose_commercial_need(
            {
                "nicho": "restaurante",
                "web_status": "unknown",
                "evidence": ["instagram_activo"],
            }
        )

        self.assertEqual(diagnosis.service_key, "captacion_local")
        self.assertNotEqual(diagnosis.service_label, "")
        self.assertNotEqual(diagnosis.claim_mode, "no_target")

    def test_detects_conversion_need_from_verified_web_friction(self):
        diagnosis = diagnose_commercial_need(
            {
                "nicho": "arquitectura",
                "web_status": "needs_refresh",
                "evidence": ["web_sin_cta", "formularios_dispersos"],
            }
        )

        self.assertEqual(diagnosis.service_key, "web_conversion")
        self.assertIn("web", diagnosis.observed_evidence[0].lower())
        self.assertIn("consultas", diagnosis.expected_outcome.lower())
        self.assertGreaterEqual(diagnosis.confidence, 0.8)
        self.assertEqual(diagnosis.claim_mode, "assertive")

    def test_combines_web_and_local_seo_when_both_problems_are_linked(self):
        diagnosis = diagnose_commercial_need(
            {
                "nicho": "clinica_medica",
                "web_status": "none",
                "evidence": ["ficha_local_activa", "sin_web_oficial"],
            }
        )

        self.assertEqual(diagnosis.service_key, "captacion_local")
        self.assertIn("seo local", diagnosis.service_label.lower())
        self.assertIn("landing", diagnosis.service_label.lower())
        self.assertEqual(diagnosis.decision_maker, "gerencia o propiedad")

    def test_detects_ecommerce_recovery_need(self):
        diagnosis = diagnose_commercial_need(
            {
                "nicho": "ecommerce_tienda",
                "web_status": "good",
                "evidence": ["catalogo_sin_checkout", "checkout_manual"],
            }
        )

        self.assertEqual(diagnosis.service_key, "ecommerce_recovery")
        self.assertIn("ventas", diagnosis.expected_outcome.lower())
        self.assertIn("direccion", diagnosis.decision_maker.lower())

    def test_detects_whatsapp_instagram_automation_need(self):
        diagnosis = diagnose_commercial_need(
            {
                "nicho": "estetica_belleza",
                "web_status": "good",
                "instagram": "clinicaskin",
                "evidence": ["instagram_activo", "sin_flujo_whatsapp", "reserva_por_dm"],
            }
        )

        self.assertEqual(diagnosis.service_key, "whatsapp_instagram")
        self.assertIn("instagram", diagnosis.service_label.lower())
        self.assertIn("agenda", diagnosis.expected_outcome.lower())

    def test_detects_call_automation_need(self):
        diagnosis = diagnose_commercial_need(
            {
                "nicho": "taller_mecanico",
                "web_status": "good",
                "evidence": ["telefono_visible", "llamadas_repetidas", "citas_manual"],
            }
        )

        self.assertEqual(diagnosis.service_key, "call_automation")
        self.assertIn("llamadas", diagnosis.pain_hypothesis.lower())
        self.assertEqual(diagnosis.decision_maker, "operaciones o gerencia")

    def test_detects_autoprospecting_need(self):
        diagnosis = diagnose_commercial_need(
            {
                "nicho": "consultora_negocio",
                "web_status": "good",
                "evidence": ["prospeccion_manual", "servicio_b2b"],
            }
        )

        self.assertEqual(diagnosis.service_key, "bot_prospeccion")
        self.assertIn("oportunidades", diagnosis.expected_outcome.lower())
        self.assertEqual(diagnosis.decision_maker, "direccion comercial o growth")

    def test_detects_application_creation_need(self):
        diagnosis = diagnose_commercial_need(
            {
                "nicho": "despacho_legal",
                "web_status": "good",
                "evidence": ["formulario_pdf", "seguimiento_manual", "sin_portal_clientes"],
            }
        )

        self.assertEqual(diagnosis.service_key, "business_app")
        self.assertIn("portal", diagnosis.service_label.lower())
        self.assertIn("operacion", diagnosis.expected_outcome.lower())

    def test_low_confidence_uses_question_claim_mode(self):
        diagnosis = diagnose_commercial_need(
            {
                "nicho": "clinica_medica",
                "web_status": "unknown",
                "evidence": [],
            }
        )

        self.assertLess(diagnosis.confidence, 0.7)
        self.assertEqual(diagnosis.claim_mode, "question")
        self.assertIn("podria", diagnosis.pain_hypothesis.lower())
        self.assertTrue(
            diagnosis.observed_evidence == []
            or diagnosis.observed_evidence == ["evidencia observada insuficiente"]
        )
        self.assertFalse(any("nicho_" in item for item in diagnosis.observed_evidence))

    def test_b2b_niche_without_evidence_stays_question_only(self):
        diagnosis = diagnose_commercial_need(
            {
                "nicho": "consultora_negocio",
                "web_status": "good",
                "evidence": [],
            }
        )

        self.assertEqual(diagnosis.service_key, "bot_prospeccion")
        self.assertLess(diagnosis.confidence, 0.7)
        self.assertEqual(diagnosis.claim_mode, "question")
        self.assertFalse(any("nicho_" in item for item in diagnosis.observed_evidence))


if __name__ == "__main__":
    unittest.main()
