import sys
import types
import unittest
from datetime import date
from unittest.mock import patch

import preparar_tanda_premium as batch_module
from preparar_tanda_premium import (
    InsufficientQualifiedLeads,
    build_batch,
    deterministic_premium_message,
    discover_official_web,
    generate_premium_message,
    generate_messages_parallel,
    select_batch,
    save_batch,
    verify_candidates_parallel,
)


def lead(name, phone, score):
    return {
        "nombre": name,
        "telefono": phone,
        "probability_score": score,
        "country": "ES",
        "contact_confidence": 0.9,
        "blocks": [],
        "ticket": "medio",
        "opens_saturday": True,
        "opens_sunday": True,
    }


class PrepareBatchTests(unittest.TestCase):
    @patch("preparar_tanda_premium.load_contacted", return_value=set())
    @patch("preparar_tanda_premium.verify_candidates_parallel", return_value=[])
    def test_restaurants_now_enter_verification(self, verify, _contacted):
        # Restaurantes RE-INCLUIDOS: ya consumen presupuesto de verificación como
        # cualquier nicho válido (antes se filtraban como no_target antes de verificar).
        restaurant = {
            "nombre": "Restaurante Activo",
            "telefono": "34611111111",
            "nicho": "restaurante",
            "instagram": "restauranteactivo",
        }
        barber = {
            "nombre": "Barberia Norte",
            "telefono": "34622222222",
            "nicho": "barberia_peluqueria",
            "opens_saturday": True,
            "opens_sunday": True,
        }

        build_batch([restaurant, barber], objective=1, minimum=0, reserve_size=0, max_verify=2)

        verified_names = {item["nombre"] for item in verify.call_args.args[0]}
        self.assertIn("Restaurante Activo", verified_names)

    def test_verified_appointment_site_without_booking_adds_observed_gap(self):
        enriched = batch_module.enrich_conversion_evidence(
            {
                "nombre": "Belleza Norte",
                "nicho": "estetica_belleza",
                "web_status": "good",
                "web_confidence": 0.92,
                "evidence": ["web_oficial:https://belleza.example"],
            },
            {
                "https://belleza.example": {
                    "ok": True,
                    "has_booking_flow": False,
                    "has_whatsapp_link": False,
                }
            },
        )

        self.assertTrue(enriched["missing_booking"])
        self.assertTrue(enriched["automation_fit"])
        self.assertIn("sin_reserva_online_visible", enriched["evidence"])

    def test_public_listing_with_explicit_saturday_hours_adds_only_observed_evidence(self):
        enriched = batch_module.enrich_public_listing_evidence(
            {
                "nombre": "Barbearia Candeias",
                "nicho": "barberia_peluqueria",
                "id": "node/10158873821",
                "direccion": "Rua Mouzinho de Albuquerque 56 Coimbra",
                "horario": "Mo-Fr 09:00-19:00; Sa 09:00-18:00",
                "opens_saturday": True,
            },
            when=date(2026, 6, 27),
        )

        self.assertIn("ficha_publica_verificada", enriched["evidence"])
        self.assertIn("horario_sabado_publicado", enriched["evidence"])
        self.assertNotIn("sin_reserva_online_visible", enriched["evidence"])

    def test_portuguese_weekend_listing_message_is_specific_and_question_based(self):
        result = deterministic_premium_message(
            {
                "nombre": "Barbearia Candeias",
                "ciudad": "Coimbra",
                "nicho": "barberia_peluqueria",
                "telefono": "351911810877",
                "idioma": "Portugues",
                "web_status": "unknown",
                "opens_saturday": True,
                "evidence": ["ficha_publica_verificada", "horario_sabado_publicado"],
            },
            when=date(2026, 6, 27),
        )

        text = result["texto"].lower()
        self.assertIn("horario_como_gancho", result["quality_errors"])
        self.assertIn("ficha pública", text)
        self.assertIn("sábado", text)
        self.assertIn("escolher profissional", text)
        self.assertIn("quem gere", text)

    def test_weekend_ecommerce_message_talks_about_sales_not_appointments(self):
        result = deterministic_premium_message(
            {
                "nombre": "Bicicletas Naga",
                "ciudad": "Murcia",
                "nicho": "ecommerce_tienda",
                "telefono": "34637713328",
                "idioma": "Espanol",
                "web_status": "unknown",
                "opens_saturday": True,
                "evidence": ["ficha_publica_verificada", "horario_sabado_publicado"],
            },
            when=date(2026, 6, 27),
        )

        text = result["texto"].lower()
        self.assertIn("horario_como_gancho", result["quality_errors"])
        self.assertIn("stock", text)
        self.assertIn("compra", text)
        self.assertIn("ventas", text)
        self.assertNotIn("proponer horarios", text)

    def test_weekend_hotel_message_talks_about_stays_and_reservations(self):
        result = deterministic_premium_message(
            {
                "nombre": "Solar Branco Eco Estate",
                "ciudad": "Ponta Delgada",
                "nicho": "hotel_alojamiento",
                "telefono": "351919076779",
                "idioma": "Portugues",
                "web_status": "unknown",
                "opens_sunday": True,
                "evidence": ["ficha_publica_verificada", "horario_domingo_publicado"],
            },
            when=date(2026, 6, 28),
        )

        text = result["texto"].lower()
        self.assertIn("horario_como_gancho", result["quality_errors"])
        self.assertIn("disponibilidade", text)
        self.assertIn("estadia", text)
        self.assertIn("reservas", text)

    def test_weekend_messages_have_human_variants_for_same_niche_and_city(self):
        base = {
            "ciudad": "Coimbra",
            "nicho": "barberia_peluqueria",
            "idioma": "Portugues",
            "web_status": "unknown",
            "opens_saturday": True,
            "evidence": ["ficha_publica_verificada", "horario_sabado_publicado"],
        }
        first = deterministic_premium_message(
            {**base, "nombre": "Barbearia Candeias", "telefono": "351911810877"},
            when=date(2026, 6, 27),
        )
        second = deterministic_premium_message(
            {**base, "nombre": "Barbearia Ponto H", "telefono": "351934829393"},
            when=date(2026, 6, 27),
        )

        self.assertNotEqual(first["fingerprint"], second["fingerprint"])

    def test_weekend_selection_requires_explicit_opening_for_that_day(self):
        self.assertTrue(
            batch_module.open_for_outreach_date(
                {"opens_saturday": True, "opens_sunday": False},
                date(2026, 6, 27),
            )
        )
        self.assertFalse(
            batch_module.open_for_outreach_date(
                {"opens_saturday": None, "opens_sunday": True},
                date(2026, 6, 27),
            )
        )

    def test_preliminary_rank_prefers_active_social_over_low_signal_local_business(self):
        active = {
            "nombre": "Restaurante Activo",
            "telefono": "34611111111",
            "nicho": "restaurante",
            "instagram": "https://instagram.com/restauranteactivo",
        }
        passive = {
            "nombre": "Restaurante Pasivo",
            "telefono": "34622222222",
            "nicho": "restaurante",
        }

        self.assertGreater(
            batch_module.preliminary_rank(active),
            batch_module.preliminary_rank(passive),
        )

    def test_preliminary_rank_keeps_high_value_above_low_ticket_social(self):
        clinic = {
            "nombre": "Clínica Norte",
            "telefono": "34611111111",
            "nicho": "clinica_medica",
        }
        restaurant = {
            "nombre": "Restaurante Activo",
            "telefono": "34622222222",
            "nicho": "restaurante",
            "instagram": "https://instagram.com/restauranteactivo",
        }

        self.assertGreater(
            batch_module.preliminary_rank(clinic),
            batch_module.preliminary_rank(restaurant),
        )

    def test_selection_prefers_commercial_priority_over_legacy_probability(self):
        candidates = [
            {
                **lead("Interesado", "34611111111", 70),
                "commercial_priority_score": 92,
            },
            {
                **lead("Caro pero pasivo", "34622222222", 95),
                "commercial_priority_score": 40,
            },
        ]

        selected, _ = select_batch(candidates, objective=2, minimum=1)

        self.assertEqual([item["nombre"] for item in selected], ["Interesado", "Caro pero pasivo"])

    @patch("preparar_tanda_premium.load_contacted", return_value=set())
    @patch("preparar_tanda_premium.generate_messages_parallel")
    @patch("preparar_tanda_premium.verify_candidates_parallel")
    def test_batch_keeps_reserve_candidates_beyond_daily_target(
        self,
        verify,
        generate,
        _contacted,
    ):
        candidates = [
            lead(f"Lead {index}", str(34610000000 + index), 80 - index)
            for index in range(4)
        ]
        verify.side_effect = lambda items, contacted: [
            {
                **item,
                "web_status": "none",
                "web_confidence": 0.9,
                "lead_quality_score": 82,
                "commercial_priority_score": 80 - index,
                "evidence": [f"web_oficial:https://lead{index}.example"],
            }
            for index, item in enumerate(items)
        ]
        generate.side_effect = lambda items: [
            {
                "texto": f"Hola. Mensaje específico para {item['nombre']}. ¿Te lo enseño?",
                "quality_errors": [],
                "fingerprint": f"fp-{index}",
                "motor": "gemini:test",
                "fallback": False,
            }
            for index, item in enumerate(items)
        ]

        approved, _ = build_batch(
            candidates,
            objective=2,
            minimum=2,
            reserve_size=2,
            max_verify=4,
        )

        self.assertEqual(len(approved), 4)

    @patch("preparar_tanda_premium.load_contacted", return_value=set())
    @patch("preparar_tanda_premium.generate_messages_parallel")
    @patch("preparar_tanda_premium.verify_candidates_parallel")
    def test_batch_order_uses_service_learning_adjustment(
        self,
        verify,
        generate,
        _contacted,
    ):
        candidates = [
            {**lead("Clinica Agenda", "34611111111", 80), "nicho": "clinica_medica"},
            {**lead("Growth Bot", "34622222222", 80), "nicho": "consultora_negocio"},
        ]
        verify.side_effect = lambda items, contacted: [
            {
                **item,
                "web_status": "good",
                "web_confidence": 0.9,
                "lead_quality_score": 86,
                "commercial_priority_score": 82,
                "evidence": [
                    f"web_oficial:https://{item['nombre'].lower().replace(' ', '')}.example",
                    "sin_flujo_whatsapp",
                ],
            }
            for item in items
        ]
        generate.side_effect = lambda items: [
            {
                "texto": f"Hola. Mensaje especifico para {item['nombre']}. Te cuento una idea?",
                "quality_errors": [],
                "fingerprint": f"fp-{index}",
                "motor": "gemini:test",
                "fallback": False,
            }
            for index, item in enumerate(items)
        ]

        approved, _ = build_batch(
            candidates,
            objective=2,
            minimum=2,
            reserve_size=0,
            max_verify=2,
            learning_adjustments={"bot_prospeccion": 12, "whatsapp_agenda": -8},
        )

        self.assertEqual(approved[0]["nombre"], "Growth Bot")
        self.assertGreater(approved[0]["learned_closing_score"], approved[1]["learned_closing_score"])

    def test_batch_is_unique_and_sorted(self):
        candidates = [
            lead("A", "34611111111", 70),
            lead("B", "34622222222", 95),
            lead("C", "34633333333", 82),
            lead("Duplicado", "34622222222", 60),
        ]

        selected, rejected = select_batch(candidates, objective=3, minimum=2)

        self.assertEqual([item["nombre"] for item in selected], ["B", "C", "A"])
        self.assertEqual(len({item["telefono"] for item in selected}), 3)
        self.assertTrue(any(item.get("rechazo") == "telefono_duplicado" for item in rejected))

    def test_ineligible_candidate_is_rejected(self):
        candidates = [
            lead("A", "34611111111", 90),
            {**lead("B", "34622222222", 95), "blocks": ["identidad_contradictoria"]},
        ]

        selected, rejected = select_batch(candidates, objective=2, minimum=1)

        self.assertEqual([item["nombre"] for item in selected], ["A"])
        self.assertTrue(any(item.get("rechazo") == "no_elegible_whatsapp" for item in rejected))

    def test_batch_below_minimum_fails_closed(self):
        with self.assertRaises(InsufficientQualifiedLeads):
            select_batch([lead("A", "34611111111", 90)], objective=20, minimum=10)

    @patch("preparar_tanda_premium.load_contacted", return_value=set())
    @patch("preparar_tanda_premium.generate_premium_message")
    @patch("preparar_tanda_premium.verify_candidate")
    def test_premium_batch_rejects_generic_fallback(
        self,
        verify,
        generate,
        _contacted,
    ):
        verify.side_effect = lambda item, contacted: {
            **item,
            "country": "ES",
            "contact_confidence": 0.9,
            "probability_score": 90,
            "lead_quality_score": 82,
            "commercial_priority_score": 82,
            "web_status": "none",
            "web_confidence": 0.9,
            "evidence": ["web_oficial:https://movil.example"],
            "ticket": "medio",
            "blocks": [],
        }
        generate.return_value = {
            "texto": "Hola. Vi vuestro negocio y tengo una idea. ¿Te la enseño?",
            "quality_errors": [],
            "fingerprint": "fallback",
            "motor": "plantilla",
            "fallback": True,
        }

        with self.assertRaises(InsufficientQualifiedLeads):
            build_batch(
                [lead("A", "34611111111", 90)],
                objective=1,
                minimum=1,
                max_verify=1,
            )

    @patch("preparar_tanda_premium.load_contacted", return_value=set())
    @patch("preparar_tanda_premium.generate_premium_message")
    @patch("preparar_tanda_premium.verify_candidate")
    def test_batch_rejects_phone_lead_without_closing_intent(
        self,
        verify,
        generate,
        _contacted,
    ):
        verify.side_effect = lambda item, contacted: {
            **item,
            "country": "ES",
            "contact_confidence": 0.75,
            "probability_score": 95,
            "lead_quality_score": 38,
            "commercial_priority_score": 40,
            "web_status": "unknown",
            "web_confidence": 0.0,
            "evidence": [],
            "ticket": "alto",
            "blocks": ["web_no_confirmada"],
        }
        generate.return_value = {
            "texto": "Hola. Tengo una idea concreta para vuestro negocio. ¿Te la enseño?",
            "quality_errors": [],
            "fingerprint": "weak",
                "motor": "gemini:test",
            "fallback": False,
        }

        with self.assertRaises(InsufficientQualifiedLeads):
            build_batch(
                [lead("Lead Flojo", "34611111111", 95)],
                objective=1,
                minimum=1,
                max_verify=1,
            )

    def test_report_shows_closing_service_and_pain(self):
        report = batch_module._render_report(
            [
                {
                    "nombre": "Growth Studio",
                    "telefono": "34611111111",
                    "ciudad": "Madrid",
                    "ticket": "alto",
                    "web_status": "good",
                    "web_url_verified": "https://growth.example",
                    "service_label": "bot de prospeccion automatica tipo Apollo propio",
                    "commercial_pain": "dependencia de busquedas manuales para conseguir clientes",
                    "closing_grade": "A",
                    "closing_score": 86,
                    "closing_reasons": ["perfil_cierre_coherente"],
                    "score_reasons": ["presencia_social_activa"],
                    "mensaje": "Hola. Vi Growth Studio y tengo una idea concreta. ¿Te la enseño?",
                }
            ],
            [],
        )

        self.assertIn("cierre A (86/100)", report)
        self.assertIn("Servicio: bot de prospeccion", report)
        self.assertIn("Dolor: dependencia de busquedas manuales", report)
        self.assertIn("Motivos cierre: perfil_cierre_coherente", report)
        self.assertNotIn("- Oferta:", report)

    @patch("preparar_tanda_premium.load_contacted", return_value=set())
    @patch("preparar_tanda_premium.generate_premium_message")
    @patch("preparar_tanda_premium.verify_candidate")
    def test_deep_verification_budget_is_reserved_for_mobile_numbers(
        self,
        verify,
        generate,
        _contacted,
    ):
        verify.side_effect = lambda item, contacted: {
            **item,
            "country": "ES",
            "contact_confidence": 0.9,
            "probability_score": 90,
            "lead_quality_score": 82,
            "commercial_priority_score": 82,
            "web_status": "none",
            "web_confidence": 0.9,
            "evidence": ["web_oficial:https://movil.example"],
            "ticket": "medio",
            "blocks": [],
        }
        generate.return_value = {
            "texto": "Hola. Vi vuestro negocio y detecté una mejora concreta. ¿Te la enseño?",
            "quality_errors": [],
            "fingerprint": "abc",
            "motor": "gemini:test",
            "fallback": False,
        }
        candidates = [
            {
                "nombre": "Fijo premium",
                "telefono": "34944111222",
                "nicho": "hotel_alojamiento",
            },
            {
                "nombre": "Móvil válido",
                "telefono": "34611111111",
                "nicho": "barberia_peluqueria",
                "opens_saturday": True,
                "opens_sunday": True,
            },
        ]

        approved, _ = build_batch(candidates, objective=1, minimum=1, max_verify=1)

        self.assertEqual(approved[0]["nombre"], "Móvil válido")
        self.assertEqual(verify.call_count, 1)

    @patch("preparar_tanda_premium.verify_candidate")
    def test_parallel_verification_preserves_priority_order(self, verify):
        verify.side_effect = lambda item, contacted: {**item, "verified": True}
        candidates = [
            {"nombre": "Primero"},
            {"nombre": "Segundo"},
            {"nombre": "Tercero"},
        ]

        result = verify_candidates_parallel(candidates, set(), max_workers=3)

        self.assertEqual(
            [item["nombre"] for item in result],
            ["Primero", "Segundo", "Tercero"],
        )

    @patch("preparar_tanda_premium.generate_premium_message")
    def test_parallel_message_generation_preserves_priority_order(self, generate):
        generate.side_effect = lambda item: {"texto": item["nombre"]}
        candidates = [
            {"nombre": "Primero"},
            {"nombre": "Segundo"},
            {"nombre": "Tercero"},
        ]

        result = generate_messages_parallel(candidates, max_workers=3)

        self.assertEqual(
            [item["texto"] for item in result],
            ["Primero", "Segundo", "Tercero"],
        )

    def test_deterministic_premium_copy_is_safe_for_unknown_web(self):
        result = deterministic_premium_message(
            {
                "nombre": "Clínica Norte",
                "ciudad": "Madrid",
                "nicho": "clinica_medica",
                "telefono": "34611111111",
                "idioma": "Espanol",
                "web_status": "unknown",
            }
        )

        self.assertFalse(result["fallback"])
        self.assertEqual(result["motor"], "deterministic_premium")
        self.assertEqual(result["quality_errors"], [])
        self.assertIn("Clínica Norte", result["texto"])
        self.assertNotIn("no tiene web", result["texto"].lower())
        self.assertNotIn("detecté", result["texto"].lower())
        self.assertNotIn("mejora concreta", result["texto"].lower())
        self.assertLessEqual(len(result["texto"]), 360)

    def test_deterministic_premium_copy_supports_portuguese(self):
        result = deterministic_premium_message(
            {
                "nombre": "Hotel Aurora",
                "ciudad": "Porto",
                "nicho": "hotel_alojamiento",
                "telefono": "351912345678",
                "idioma": "Portugues",
                "web_status": "broken",
            }
        )

        self.assertEqual(result["quality_errors"], [])
        self.assertIn("Olá", result["texto"])
        self.assertIn("reservas", result["texto"])

    def test_deterministic_copy_uses_specific_offer_not_generic_web_preview(self):
        result = deterministic_premium_message(
            {
                "nombre": "Tienda Norte",
                "ciudad": "Madrid",
                "nicho": "ecommerce_tienda",
                "telefono": "34611111111",
                "idioma": "Espanol",
                "web_status": "good",
                "web": "https://tiendanorte.example",
            }
        )

        text = result["texto"].lower()
        self.assertEqual(result["quality_errors"], [])
        self.assertIn("ventas", text)
        self.assertNotIn("ejemplo visual de una página web", text)
        self.assertNotIn("no encontré", text)

    def test_deterministic_copy_can_sell_prospecting_bot(self):
        result = deterministic_premium_message(
            {
                "nombre": "Growth Studio",
                "ciudad": "Madrid",
                "nicho": "consultora_negocio",
                "telefono": "34611111111",
                "idioma": "Espanol",
                "web_status": "good",
            }
        )

        text = result["texto"].lower()
        self.assertEqual(result["quality_errors"], [])
        self.assertIn("bot", text)
        self.assertTrue("oportunidades" in text or "mensajes listos" in text)
        self.assertNotIn("pagina web", text)

    def test_deterministic_copy_uses_agenda_angle_for_clinic(self):
        result = deterministic_premium_message(
            {
                "nombre": "Clinica Norte",
                "ciudad": "Madrid",
                "nicho": "clinica_medica",
                "telefono": "34611111111",
                "idioma": "Espanol",
                "web_status": "good",
            }
        )

        text = result["texto"].lower()
        self.assertEqual(result["quality_errors"], [])
        self.assertIn("whatsapp", text)
        self.assertIn("citas", text)
        self.assertNotIn("ejemplo visual de una página web", text)

    def test_saturday_whatsapp_does_not_add_a_generic_weekend_apology(self):
        result = deterministic_premium_message(
            {
                "nombre": "Clínica Norte",
                "ciudad": "Madrid",
                "nicho": "clinica_medica",
                "telefono": "34611111111",
                "idioma": "Espanol",
                "web_status": "unknown",
            },
            when=date(2026, 6, 20),
        )

        self.assertNotIn("sábado", result["texto"].lower())
        self.assertNotIn("no hace falta", result["texto"].lower())
        self.assertLessEqual(len(result["texto"]), 360)

    def test_portuguese_vet_message_names_the_verified_gap_and_specific_flow(self):
        result = deterministic_premium_message(
            {
                "nombre": "Centro Veterinário Norte",
                "ciudad": "Coimbra",
                "nicho": "veterinaria",
                "telefono": "351919104996",
                "idioma": "Portugues",
                "web_status": "good",
                "web_confidence": 0.92,
                "missing_booking": True,
                "evidence": ["web_oficial:https://vet.example", "sin_reserva_online_visible"],
            },
            when=date(2026, 6, 27),
        )

        text = result["texto"].lower()
        self.assertEqual(result["quality_errors"], [])
        self.assertIn("marcação online", text)
        self.assertIn("motivo da consulta", text)
        self.assertIn("horários", text)
        self.assertNotIn("Ãƒ", result["texto"])

    def test_slow_verified_web_copy_mentions_loading_not_mobile_defect(self):
        result = deterministic_premium_message(
            {
                "nombre": "Clínica Frontela",
                "ciudad": "Madrid",
                "nicho": "clinica_medica",
                "telefono": "34640541550",
                "idioma": "Espanol",
                "web_status": "needs_refresh",
                "evidence": [
                    "web_oficial:https://example.test",
                    "mobile:True",
                    "slow:True",
                ],
            }
        )

        self.assertIn("cargar", result["texto"].lower())
        self.assertNotIn("navegación móvil", result["texto"].lower())

    def test_deterministic_variants_do_not_clone_same_city_and_niche(self):
        first = deterministic_premium_message(
            {
                "nombre": "Albergue Claret",
                "ciudad": "Bilbao",
                "nicho": "hotel_alojamiento",
                "telefono": "34609087620",
                "idioma": "Espanol",
                "web_status": "unknown",
            }
        )
        second = deterministic_premium_message(
            {
                "nombre": "Blue Bilbao",
                "ciudad": "Bilbao",
                "nicho": "hotel_alojamiento",
                "telefono": "34638038747",
                "idioma": "Espanol",
                "web_status": "unknown",
            }
        )

        self.assertNotEqual(first["fingerprint"], second["fingerprint"])

    @patch("preparar_tanda_premium.message_strategy.generate_with_gemini")
    def test_premium_generation_blocks_without_gemini(self, gemini):
        gemini.return_value = {"ok": False, "error": "unavailable"}
        result = generate_premium_message(
            {
                "nombre": "Clínica Norte",
                "ciudad": "Madrid",
                "nicho": "clinica_medica",
                "telefono": "34611111111",
                "idioma": "Espanol",
                "web_status": "unknown",
                "ticket": "alto",
                "recommended_offer": "auditoria_digital",
            }
        )

        self.assertEqual(result["motor"], "rechazado:gemini")
        self.assertEqual(result["texto"], "")
        self.assertTrue(result["fallback"])

    @patch("preparar_tanda_premium.message_strategy.generate_with_gemini")
    def test_premium_generation_messages_restaurant(self, gemini):
        gemini.return_value = {
            "ok": True,
            "text": "Hola, soy Alex de AstroNexo Studio. Vi una oportunidad concreta para facilitar pedidos. ¿Te enseño una preview?",
            "model": "test",
            "fingerprint": "restaurant-test",
        }
        # Restaurantes RE-INCLUIDOS: generan mensaje personalizado (web/visibilidad).
        result = generate_premium_message(
            {
                "nombre": "Restaurante Sol",
                "ciudad": "Madrid",
                "nicho": "restaurante",
                "telefono": "34611111111",
                "idioma": "Espanol",
                "web_status": "unknown",
            }
        )

        self.assertNotEqual(result["texto"], "")
        self.assertNotIn("lead_excluido_no_target", result.get("quality_errors", []))
        self.assertEqual(result.get("quality_errors", []), [])

    @patch("preparar_tanda_premium.message_strategy.generate_with_gemini")
    def test_ai_generation_with_evidence_errors_is_blocked(self, gemini):
        gemini.return_value = {"ok": False, "error": "claim_sin_evidencia"}
        unused_copy = {
            "texto": "Hola. No encontrÃ© vuestra web y os enseÃ±o una landing.",
            "motor": "groq:test",
            "fallback": False,
            "quality_errors": ["claim_sin_evidencia"],
            "fingerprint": "unsafe-ai",
        }

        result = generate_premium_message(
            {
                "nombre": "Hotel Aurora",
                "ciudad": "Madrid",
                "nicho": "hotel_alojamiento",
                "telefono": "34611111111",
                "idioma": "Espanol",
                "web_status": "good",
                "ticket": "alto",
                "recommended_offer": "auditoria_digital",
                "evidence": ["web_sin_cta"],
            }
        )

        self.assertEqual(result["motor"], "rechazado:gemini")
        self.assertIn("gemini_requerido:claim_sin_evidencia", result["quality_errors"])
        self.assertNotIn("no encontrÃ© vuestra web", result["texto"].lower())

    def test_web_discovery_has_bounded_search_and_fetch_budget(self):
        created = []

        class FakeDDGS:
            def __init__(self, **kwargs):
                created.append(kwargs)
                self.calls = []

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def text(self, _query, max_results=6, **kwargs):
                self.calls.append(kwargs)
                created.append({"text_kwargs": kwargs})
                return [
                    {
                        "title": f"Clínica Norte oficial {index}",
                        "href": f"https://clinicanorte{index}.example",
                    }
                    for index in range(max_results)
                ]

        fake_module = types.SimpleNamespace(DDGS=FakeDDGS)
        failed_page = {
            "ok": False,
            "title": "",
            "mobile": False,
            "slow": False,
            "url": "",
        }
        with (
            patch.dict(sys.modules, {"ddgs": fake_module}),
            patch.object(batch_module, "fetch_web", return_value=failed_page) as fetch,
        ):
            _fetched, candidates, completed = discover_official_web(
                {"nombre": "Clínica Norte", "ciudad": "Madrid", "web": ""}
            )

        self.assertEqual(created[0]["timeout"], batch_module.SEARCH_TIMEOUT_SECONDS)
        self.assertEqual(created[1]["text_kwargs"]["backend"], "duckduckgo")
        self.assertLessEqual(fetch.call_count, batch_module.MAX_DISCOVERY_FETCHES)
        self.assertLessEqual(len(candidates), batch_module.MAX_DISCOVERY_FETCHES)
        self.assertFalse(completed)


if __name__ == "__main__":
    unittest.main()
