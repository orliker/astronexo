import unittest

from lead_scoring import (
    eligible_for_email,
    eligible_for_whatsapp,
    score_lead,
)
import cualificador


class LeadScoringTests(unittest.TestCase):
    def test_interest_signals_outrank_niche_name_alone(self):
        interested_medium = score_lead(
            {
                "nicho": "gimnasio_academia",
                "web_status": "needs_refresh",
                "web_confidence": 0.9,
                "review_count": 350,
                "growth_signals": ["nueva_sede", "contratando"],
                "recent_activity": True,
                "owner_contact": True,
                "contact_confidence": 0.95,
                "evidence": ["web_oficial:test", "mobile:false"],
            }
        )
        passive_high_ticket = score_lead(
            {
                "nicho": "hotel_alojamiento",
                "web_status": "unknown",
                "review_count": 0,
                "growth_signals": [],
                "contact_confidence": 0.75,
                "evidence": [],
            }
        )

        self.assertGreater(
            interested_medium["commercial_priority_score"],
            passive_high_ticket["commercial_priority_score"],
        )
        self.assertGreaterEqual(interested_medium["intent_score"], 25)

    def test_unverified_claims_reduce_priority(self):
        verified = score_lead(
            {
                "nicho": "clinica_medica",
                "web_status": "broken",
                "web_confidence": 0.9,
                "contact_confidence": 0.9,
                "contact_source": "official_site",
                "evidence": ["web_no_carga:https://example.test"],
            }
        )
        uncertain = score_lead(
            {
                "nicho": "clinica_medica",
                "web_status": "unknown",
                "web_confidence": 0,
                "contact_confidence": 0.75,
                "evidence": [],
            }
        )

        self.assertGreater(verified["evidence_score"], uncertain["evidence_score"])
        self.assertGreater(verified["commercial_priority_score"], uncertain["commercial_priority_score"])

    def test_growth_and_bad_web_outrank_low_signal_restaurant(self):
        premium = score_lead(
            {
                "nicho": "hotel_alojamiento",
                "web_status": "needs_refresh",
                "review_count": 420,
                "growth_signals": ["nueva_sede"],
                "owner_contact": True,
                "contact_confidence": 0.95,
            }
        )
        weak = score_lead(
            {
                "nicho": "restaurante",
                "web_status": "none",
                "review_count": 3,
                "growth_signals": [],
                "owner_contact": False,
                "contact_confidence": 0.7,
            }
        )

        self.assertGreater(
            premium["probability_score"],
            weak["probability_score"],
        )

    def test_low_ticket_never_enters_email(self):
        scored = score_lead(
            {
                "nicho": "barberia_peluqueria",
                "web_status": "none",
                "email": "contacto@ejemplo.com",
                "contact_confidence": 0.9,
            }
        )

        self.assertEqual(scored["ticket"], "bajo")
        self.assertFalse(eligible_for_email(scored))

    def test_medium_high_email_requires_strong_probability(self):
        scored = score_lead(
            {
                "nicho": "consultora_negocio",
                "web_status": "good",
                "email": "contacto@ejemplo.com",
                "contact_confidence": 0.9,
            }
        )

        self.assertIn(scored["ticket"], {"medio", "alto"})
        self.assertFalse(eligible_for_email(scored))

    def test_whatsapp_can_accept_low_ticket_when_probability_is_real(self):
        scored = score_lead(
            {
                "nicho": "restaurante",
                "web_status": "none",
                "telefono": "34611763411",
                "country": "ES",
                "contact_confidence": 0.9,
                "owner_contact": True,
                "review_count": 180,
                "recent_activity": True,
                "tiene_social": True,
            }
        )

        self.assertEqual(scored["ticket"], "bajo")
        self.assertTrue(eligible_for_whatsapp(scored))

    def test_verified_direct_mobile_makes_high_ticket_no_web_actionable(self):
        scored = score_lead(
            {
                "nicho": "hotel_alojamiento",
                "web_status": "none",
                "telefono": "34611111111",
                "country": "ES",
                "contact_confidence": 0.75,
                "blocks": [],
            }
        )

        self.assertGreaterEqual(scored["decision_maker_score"], 10)
        self.assertTrue(eligible_for_whatsapp(scored))

    def test_clear_verified_need_allows_low_ticket_whatsapp_at_47(self):
        lead = {
            "nicho": "restaurante",
            "web_status": "none",
            "web_confidence": 0.85,
            "telefono": "34611111111",
            "country": "ES",
            "contact_confidence": 0.75,
            "blocks": [],
        }
        scored = score_lead(lead)

        self.assertGreaterEqual(scored["probability_score"], 47)
        self.assertTrue(eligible_for_whatsapp(scored))

    def test_unknown_web_does_not_use_clear_need_exception(self):
        lead = {
            "nicho": "restaurante",
            "web_status": "unknown",
            "web_confidence": 0.0,
            "telefono": "34611111111",
            "country": "ES",
            "contact_confidence": 0.75,
            "probability_score": 54,
            "blocks": [],
        }

        self.assertFalse(eligible_for_whatsapp(lead))

    def test_medium_ticket_unknown_web_can_use_safe_whatsapp_copy(self):
        scored = score_lead(
            {
                "nicho": "gimnasio_academia",
                "telefono": "34611111111",
                "country": "ES",
                "web_status": "unknown",
                "web_confidence": 0.0,
                "contact_confidence": 0.75,
                "blocks": ["web_no_confirmada"],
            }
        )

        self.assertGreaterEqual(scored["probability_score"], 34)
        self.assertTrue(eligible_for_whatsapp(scored))

    def test_low_ticket_unknown_web_low_confidence_stays_out(self):
        # Política nueva: el ticket bajo sin web ES el pool natural de WhatsApp (negocios
        # pequeños sin web), pero la confianza de contacto baja sigue excluyendo.
        scored = score_lead(
            {
                "nicho": "barberia_peluqueria",
                "telefono": "34611111111",
                "country": "ES",
                "web_status": "unknown",
                "contact_confidence": 0.4,
                "blocks": ["web_no_confirmada"],
            }
        )

        self.assertFalse(eligible_for_whatsapp(scored))

    def test_active_social_low_ticket_unknown_web_can_enter_safely(self):
        scored = score_lead(
            {
                "nicho": "barberia_peluqueria",
                "telefono": "34611111111",
                "country": "ES",
                "web_status": "unknown",
                "contact_confidence": 0.75,
                "tiene_social": True,
                "blocks": ["web_no_confirmada"],
            }
        )

        self.assertGreaterEqual(scored["probability_score"], 31)
        self.assertTrue(eligible_for_whatsapp(scored))

    def test_verified_refresh_need_can_enter_whatsapp_at_medium_score(self):
        scored = score_lead(
            {
                "nicho": "gimnasio_academia",
                "telefono": "34611111111",
                "country": "ES",
                "web_status": "needs_refresh",
                "web_confidence": 0.92,
                "contact_confidence": 0.75,
                "blocks": [],
            }
        )

        self.assertTrue(eligible_for_whatsapp(scored))

    def test_verified_weekend_listing_can_enter_only_with_explicit_hours(self):
        scored = score_lead(
            {
                "nicho": "barberia_peluqueria",
                "telefono": "351911810877",
                "country": "PT",
                "web_status": "unknown",
                "contact_confidence": 0.75,
                "lead_quality_score": 74,
                "opens_saturday": True,
                "instagram": "barbeariacandeias",
                "evidence": ["ficha_publica_verificada", "horario_sabado_publicado"],
                "blocks": ["web_no_confirmada"],
            }
        )

        self.assertTrue(eligible_for_whatsapp(scored))

        scored["opens_saturday"] = False
        self.assertFalse(eligible_for_whatsapp(scored))

    def test_complete_sunday_listing_accepts_medium_quality_local_business(self):
        lead = {
            "nicho": "tatuaje",
            "telefono": "351937356243",
            "country": "PT",
            "web_status": "unknown",
            "contact_confidence": 0.75,
            "lead_quality_score": 68,
            "probability_score": 26,
            "opens_sunday": True,
            "evidence": ["ficha_publica_verificada", "horario_domingo_publicado"],
            "blocks": ["web_no_confirmada"],
        }

        self.assertTrue(eligible_for_whatsapp(lead))

    def test_weekend_listing_can_be_used_when_official_web_is_good(self):
        lead = {
            "nicho": "mueble_cocina",
            "telefono": "34642896353",
            "country": "ES",
            "web_status": "good",
            "contact_confidence": 0.75,
            "lead_quality_score": 100,
            "probability_score": 36,
            "opens_sunday": True,
            "evidence": [
                "web_oficial:https://naturalmobiliario.com",
                "ficha_publica_verificada",
                "horario_domingo_publicado",
            ],
            "blocks": [],
        }

        self.assertTrue(eligible_for_whatsapp(lead))

    def test_blocks_always_prevent_channel_selection(self):
        scored = score_lead(
            {
                "nicho": "hotel_alojamiento",
                "web_status": "none",
                "telefono": "351912345678",
                "country": "PT",
                "contact_confidence": 1.0,
                "owner_contact": True,
                "blocks": ["identidad_contradictoria"],
            }
        )

        self.assertFalse(eligible_for_whatsapp(scored))
        self.assertFalse(eligible_for_email(scored))

    def test_cualificador_respects_verified_batch_ticket(self):
        profile = cualificador.cualificar(
            "Restaurante Sol",
            {
                "nicho": "restaurante",
                "ticket": "medio",
                "recommended_offer": "automatizacion_whatsapp",
                "web_status": "needs_refresh",
                "web": "https://restaurantesol.es",
            },
        )

        self.assertEqual(profile["ticket"], "medio")


if __name__ == "__main__":
    unittest.main()
