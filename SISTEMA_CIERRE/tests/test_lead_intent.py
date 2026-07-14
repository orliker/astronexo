import unittest

from lead_intent import assess_closing_intent, eligible_for_daily_outreach


class LeadIntentTests(unittest.TestCase):
    def test_verified_clinic_with_pain_is_a_grade(self):
        lead = {
            "nombre": "Clinica Norte",
            "nicho": "clinica_medica",
            "telefono": "34611111111",
            "country": "ES",
            "contact_confidence": 0.9,
            "lead_quality_score": 78,
            "commercial_priority_score": 76,
            "web_status": "good",
            "web_confidence": 0.9,
            "tiene_social": True,
            "evidence": ["web_oficial:https://clinicanorte.es"],
            "blocks": [],
        }

        result = assess_closing_intent(lead)

        self.assertIn(result["closing_grade"], {"A+", "A"})
        self.assertTrue(result["commercial_pain"])
        self.assertTrue(eligible_for_daily_outreach(result))

    def test_weak_unknown_lead_is_not_sendable_even_with_phone(self):
        lead = {
            "nombre": "Bar Ejemplo",
            "nicho": "restaurante",
            "telefono": "34611111111",
            "country": "ES",
            "contact_confidence": 0.75,
            "lead_quality_score": 38,
            "commercial_priority_score": 40,
            "web_status": "unknown",
            "web_confidence": 0.0,
            "evidence": [],
            "blocks": ["web_no_confirmada"],
        }

        result = assess_closing_intent(lead)

        self.assertIn(result["closing_grade"], {"C", "D"})
        self.assertFalse(eligible_for_daily_outreach(result))

    def test_consultancy_gets_scraper_offer(self):
        lead = {
            "nombre": "Growth Studio",
            "nicho": "consultora_negocio",
            "telefono": "34611111111",
            "country": "ES",
            "contact_confidence": 0.9,
            "lead_quality_score": 82,
            "commercial_priority_score": 78,
            "web_status": "good",
            "web_confidence": 0.9,
            "tiene_social": True,
            "evidence": ["web_oficial:https://growth.example"],
            "blocks": [],
        }

        result = assess_closing_intent(lead)

        self.assertEqual(result["service_key"], "bot_prospeccion")
        pain = result["commercial_pain"].lower()
        self.assertTrue("clientes" in pain or "oportunidades" in pain)
        self.assertTrue(eligible_for_daily_outreach(result))

    def test_hard_blocks_prevent_outreach(self):
        result = assess_closing_intent(
            {
                "nombre": "Empresa Dudosa",
                "nicho": "hotel_alojamiento",
                "telefono": "34611111111",
                "country": "ES",
                "lead_quality_score": 90,
                "commercial_priority_score": 90,
                "contact_confidence": 1.0,
                "blocks": ["identidad_contradictoria"],
            }
        )

        self.assertEqual(result["closing_grade"], "D")
        self.assertFalse(eligible_for_daily_outreach(result))

    def test_big_chain_is_not_sendable_even_with_good_scores(self):
        result = assess_closing_intent(
            {
                "nombre": "Worten Cascais",
                "nicho": "ecommerce_tienda",
                "telefono": "34611111111",
                "country": "ES",
                "contact_confidence": 0.95,
                "lead_quality_score": 90,
                "commercial_priority_score": 90,
                "probability_score": 95,
                "web_status": "good",
                "web_confidence": 0.9,
                "evidence": ["web_oficial:https://www.worten.pt"],
                "blocks": [],
            }
        )

        self.assertEqual(result["closing_grade"], "D")
        self.assertIn("marca_o_cadena_poco_apta", result["closing_blocks"])
        self.assertFalse(eligible_for_daily_outreach(result))

    def test_verified_web_pain_can_pass_with_high_quality_and_medium_priority(self):
        result = assess_closing_intent(
            {
                "nombre": "Estudio Belleza Norte",
                "nicho": "estetica_belleza",
                "telefono": "34611111111",
                "country": "ES",
                "contact_confidence": 0.75,
                "lead_quality_score": 96,
                "commercial_priority_score": 41,
                "probability_score": 70,
                "web_status": "needs_refresh",
                "web_confidence": 0.95,
                "evidence": ["web_oficial:https://bellezanorte.example", "web_necesita_mejora"],
                "blocks": [],
            }
        )

        self.assertEqual(result["closing_grade"], "B")
        self.assertNotIn("prioridad_comercial_debil", result["closing_blocks"])
        self.assertTrue(eligible_for_daily_outreach(result))

    def test_good_web_does_not_use_medium_priority_exception(self):
        result = assess_closing_intent(
            {
                "nombre": "Estudio Sin Dolor",
                "nicho": "estetica_belleza",
                "telefono": "34611111111",
                "country": "ES",
                "contact_confidence": 0.75,
                "lead_quality_score": 96,
                "commercial_priority_score": 41,
                "probability_score": 70,
                "web_status": "good",
                "web_confidence": 0.95,
                "evidence": ["web_oficial:https://estudio.example"],
                "blocks": [],
            }
        )

        self.assertIn("prioridad_comercial_debil", result["closing_blocks"])
        self.assertFalse(eligible_for_daily_outreach(result))

    def test_verified_booking_gap_is_sendable_without_web_defect(self):
        result = assess_closing_intent(
            {
                "nombre": "Belleza Norte",
                "nicho": "estetica_belleza",
                "telefono": "34611111111",
                "country": "ES",
                "contact_confidence": 0.75,
                "lead_quality_score": 96,
                "commercial_priority_score": 35,
                "probability_score": 40,
                "web_status": "good",
                "web_confidence": 0.92,
                "missing_booking": True,
                "automation_fit": True,
                "evidence": ["web_oficial:https://belleza.example", "sin_reserva_online_visible"],
                "blocks": [],
            }
        )

        self.assertEqual(result["service_key"], "whatsapp_agenda")
        self.assertEqual(result["closing_grade"], "B")
        self.assertTrue(eligible_for_daily_outreach(result))

    def test_verified_weekend_listing_can_be_contacted_in_question_mode(self):
        result = assess_closing_intent(
            {
                "nombre": "Barbearia Candeias",
                "nicho": "barberia_peluqueria",
                "telefono": "351911810877",
                "country": "PT",
                "contact_confidence": 0.75,
                "lead_quality_score": 74,
                "commercial_priority_score": 24,
                "probability_score": 34,
                "web_status": "unknown",
                "web_confidence": 0.0,
                "opens_saturday": True,
                "evidence": ["ficha_publica_verificada", "horario_sabado_publicado"],
                "blocks": ["web_no_confirmada"],
            }
        )

        self.assertEqual(result["closing_grade"], "B")
        self.assertIn("oportunidad_local_fin_de_semana", result["closing_reasons"])
        self.assertTrue(eligible_for_daily_outreach(result))

    def test_public_listing_without_explicit_weekend_opening_stays_blocked(self):
        result = assess_closing_intent(
            {
                "nombre": "Barbearia Sin Horario",
                "nicho": "barberia_peluqueria",
                "telefono": "351911810878",
                "country": "PT",
                "contact_confidence": 0.75,
                "lead_quality_score": 74,
                "commercial_priority_score": 24,
                "probability_score": 34,
                "web_status": "unknown",
                "evidence": ["ficha_publica_verificada"],
                "blocks": ["web_no_confirmada"],
            }
        )

        self.assertFalse(eligible_for_daily_outreach(result))

    def test_sunday_listing_with_complete_local_evidence_can_be_b_grade(self):
        result = assess_closing_intent(
            {
                "nombre": "Ink Stories by Rita",
                "nicho": "tatuaje",
                "telefono": "351937356243",
                "country": "PT",
                "contact_confidence": 0.75,
                "lead_quality_score": 68,
                "commercial_priority_score": 18,
                "probability_score": 26,
                "web_status": "unknown",
                "opens_sunday": True,
                "evidence": ["ficha_publica_verificada", "horario_domingo_publicado"],
                "blocks": ["web_no_confirmada"],
            }
        )

        self.assertEqual(result["closing_grade"], "B")
        self.assertTrue(eligible_for_daily_outreach(result))

    def test_large_retail_chain_is_rejected_on_weekend(self):
        for name in (
            "Pandora Funchal",
            "Decenio Funchal",
            "Boutique dos Relógios",
            "Wells Ótica Viseu",
            "Sandro Ferrone Évora",
        ):
            with self.subTest(name=name):
                result = assess_closing_intent(
                    {
                        "nombre": name,
                        "nicho": "joyeria",
                        "telefono": "351937912562",
                        "country": "PT",
                        "contact_confidence": 0.9,
                        "lead_quality_score": 90,
                        "commercial_priority_score": 80,
                        "probability_score": 80,
                        "web_status": "good",
                        "opens_sunday": True,
                        "evidence": ["ficha_publica_verificada", "horario_domingo_publicado"],
                        "blocks": [],
                    }
                )

                self.assertIn("marca_o_cadena_poco_apta", result["closing_blocks"])
                self.assertFalse(eligible_for_daily_outreach(result))


if __name__ == "__main__":
    unittest.main()
