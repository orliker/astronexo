import unittest
from unittest.mock import patch

from message_guard import (
    message_fingerprint,
    normalize_message,
    validate_evidence_message,
    validate_message,
)
import cerebro_ia


class MessageGuardTests(unittest.TestCase):
    def test_rejects_historical_instagram_schedule_template(self):
        message = (
            "Hola, Cantina Machito. Vi en el perfil: Horario de 11:00 a 00:00. "
            "Una pregunta: ¿podría haber una oportunidad de ordenar mejor las reservas? "
            "Creamos automatización de WhatsApp e Instagram. ¿Te envío una idea breve aplicada a Cantina Machito?"
        )

        errors = validate_message(message, {"idioma": "Espanol", "web_status": "unknown"})

        self.assertIn("horario_como_gancho", errors)
        self.assertIn("plantilla_historica", errors)

    def test_rejects_truncated_message(self):
        errors = validate_message(
            "Hola, vi vuestro restaurante y",
            {"idioma": "Espanol", "web_status": "none"},
        )
        self.assertIn("truncado", errors)

    def test_rejects_language_mix(self):
        errors = validate_message(
            "OlÃ¡, equipo de La Plaza. Vi vuestra ficha y querÃ­a enseÃ±aros una idea.",
            {"idioma": "Espanol", "web_status": "unknown"},
        )
        self.assertIn("idioma_mezclado", errors)

    def test_rejects_more_than_four_lines(self):
        errors = validate_message(
            "Hola.\nVi vuestro negocio.\nTengo una idea.\nEs sencilla.\nÂ¿Te la enseÃ±o?",
            {"idioma": "Espanol", "web_status": "none"},
        )
        self.assertIn("demasiadas_lineas", errors)

    def test_rejects_categorical_no_web_claim_when_status_unknown(self):
        errors = validate_message(
            "Hola. Vi que no tenÃ©is web propia. Â¿Os enseÃ±o una idea?",
            {"idioma": "Espanol", "web_status": "unknown"},
        )
        self.assertIn("afirmacion_web_insegura", errors)

    def test_rejects_conditional_no_web_claim_when_status_unknown(self):
        errors = validate_message(
            "Hola. Vi vuestra ficha pÃºblica y pensÃ© que captarÃ­ais mÃ¡s reservas si tuvierais "
            "una web propia. Â¿Te enseÃ±o una idea?",
            {"idioma": "Espanol", "web_status": "unknown"},
        )

        self.assertIn("afirmacion_web_insegura", errors)

    def test_rejects_no_web_claim_when_verified_status_is_broken(self):
        errors = validate_message(
            "Hola. Al revisar vuestra web vi un detalle. Un negocio sin web puede perder "
            "reservas. Â¿Te enseÃ±o una mejora?",
            {"idioma": "Espanol", "web_status": "broken"},
        )

        self.assertIn("afirmacion_web_incoherente", errors)

    def test_rejects_generic_web_preview_when_business_already_has_web(self):
        errors = validate_message(
            "Hola. He preparado un ejemplo visual de una pÃ¡gina web para vosotros. Â¿Te lo enseÃ±o?",
            {"idioma": "Espanol", "web_status": "good"},
        )

        self.assertIn("oferta_web_generica_incoherente", errors)

    def test_accepts_humble_unknown_web_wording(self):
        errors = validate_message(
            "Hola. Buscando vuestro negocio no encontré fácilmente una web oficial. "
            "Se me ocurrió una mejora sencilla para captar reservas. ¿Te la enseño?",
            {"idioma": "Espanol", "web_status": "unknown"},
        )
        self.assertEqual(errors, [])

    def test_normal_word_pendiente_is_not_a_placeholder(self):
        errors = validate_message(
            "Hola. No encontrÃ© fÃ¡cilmente una web oficial vuestra. "
            "Â¿Es algo que tenÃ©is pendiente?",
            {"idioma": "Espanol", "web_status": "unknown"},
        )
        self.assertNotIn("placeholder", errors)

    def test_normalize_message_compacts_whitespace(self):
        text = normalize_message("Hola.  \n\n  Vi vuestro negocio.   Â¿Te enseÃ±o una idea?")
        self.assertEqual(text, "Hola.\nVi vuestro negocio. Â¿Te enseÃ±o una idea?")

    def test_fingerprint_ignores_business_name_and_punctuation(self):
        first = message_fingerprint(
            "Hola Restaurante Sol. No encontrÃ© fÃ¡cilmente vuestra web. Â¿Te enseÃ±o una idea?",
            business_name="Restaurante Sol",
        )
        second = message_fingerprint(
            "Hola Hotel Luna! No encontrÃ© fÃ¡cilmente vuestra web; te enseÃ±o una idea?",
            business_name="Hotel Luna",
        )
        self.assertEqual(first, second)

    @patch("cerebro_ia._generar")
    def test_cerebro_regenerates_when_deterministic_gate_fails(self, generate):
        generate.side_effect = [
            ("Hola, vi vuestro hotel y", "groq:test"),
            (
                "Hola. Buscando vuestro hotel no encontrÃ© fÃ¡cilmente una web oficial. "
                "Se me ocurriÃ³ una idea sencilla para facilitar reservas. Â¿Te la enseÃ±o?",
                "groq:test",
            ),
            (
                "Hola. Vi vuestra presencia online y me preguntaba si os ayudaria "
                "ordenar reservas y seguimiento sin cargar mas al equipo. Â¿Te enseno una nota breve?",
                "groq:test",
            ),
        ]

        result = cerebro_ia.mensaje_whatsapp(
            "Hotel Sol",
            {
                "idioma": "Espanol",
                "ciudad": "Madrid",
                "nicho": "hotel_alojamiento",
                "web_status": "unknown",
            },
        )

        self.assertEqual(result["quality_errors"], [])
        self.assertEqual(generate.call_count, 3)
        self.assertIn("truncado", generate.call_args_list[1].args[1])
        self.assertIn("claim_sin_evidencia", generate.call_args_list[2].args[1])
        self.assertLessEqual(generate.call_args_list[1].kwargs["max_tokens"], 160)

    @patch("cerebro_ia._generar")
    def test_cerebro_uses_only_a_safe_fallback_when_models_fail(self, generate):
        generate.return_value = ("Hola, no tenÃ©is web y", "groq:test")

        result = cerebro_ia.mensaje_whatsapp(
            "Hotel Sol",
            {
                "idioma": "Espanol",
                "ciudad": "Madrid",
                "nicho": "hotel_alojamiento",
                "web_status": "unknown",
            },
        )

        self.assertTrue(result["fallback"])
        self.assertTrue(result["texto"])
        self.assertEqual(result["quality_errors"], [])

    @patch("cerebro_ia._generar", return_value=(None, None))
    def test_cerebro_stops_retrying_when_no_model_answers(self, generate):
        result = cerebro_ia.mensaje_whatsapp(
            "Hotel Sol",
            {
                "idioma": "Espanol",
                "ciudad": "Madrid",
                "nicho": "hotel_alojamiento",
                "web_status": "unknown",
            },
        )

        self.assertTrue(result["fallback"])
        self.assertEqual(generate.call_count, 1)

    def test_rejects_mobile_message_over_360_characters(self):
        text = (
            "Hola. " + "Esta es una observaciÃ³n concreta sobre vuestro negocio. " * 8
            + "Â¿Te enseÃ±o la idea?"
        )
        self.assertIn(
            "demasiado_largo",
            validate_message(text, {"idioma": "Espanol", "web_status": "none"}),
        )

    def test_investigation_does_not_turn_unknown_web_into_verified_no_web(self):
        previous_cache = cerebro_ia._cache_motor
        try:
            cerebro_ia._cache_motor = [
                {
                    "nombre": "ClÃ­nica Norte",
                    "tiene_web": False,
                    "web_estado": "sin_web",
                    "nicho": "clinica_medica",
                }
            ]
            facts = cerebro_ia.investigar(
                "ClÃ­nica Norte",
                {
                    "nicho": "clinica_medica",
                    "ciudad": "Madrid",
                    "web_status": "unknown",
                },
            )
        finally:
            cerebro_ia._cache_motor = previous_cache

        self.assertIn("no se pudo confirmar", facts["situacion_web"])
        self.assertNotIn("no tiene web", facts["situacion_web"])
        self.assertNotIn("verificado", facts["situacion_web"])

    def test_blocks_message_claims_without_supporting_evidence(self):
        diagnosis = {
            "claim_mode": "assertive",
            "service_key": "seo_local",
            "service_label": "seo local y optimizacion de ficha",
            "observed_evidence": ["ficha local activa sin web oficial"],
        }

        errors = validate_evidence_message(
            "Hola. Vi que vuestra web no carga y ademas os prepararia una tienda online. "
            "Â¿Quieres que te la enseÃ±e?",
            diagnosis,
        )

        self.assertIn("claim_sin_evidencia", errors)
        self.assertIn("servicio_incoherente", errors)

    def test_broken_or_refresh_web_evidence_never_authorizes_missing_web_claim(self):
        diagnosis = {
            "claim_mode": "assertive",
            "service_key": "web_conversion",
            "service_label": "landing o web de conversion",
            "observed_evidence": [
                "la web oficial no cargo en la comprobacion",
                "la web oficial presenta margen claro de mejora",
            ],
        }

        errors = validate_evidence_message(
            "Hola. No encontrÃ© vuestra web oficial y creo que os vendrÃ­a bien rehacerla. "
            "Â¿Te enseÃ±o la idea?",
            diagnosis,
        )

        self.assertIn("claim_sin_evidencia", errors)

    def test_low_confidence_diagnosis_requires_question_language(self):
        diagnosis = {
            "claim_mode": "question",
            "service_key": "whatsapp_instagram",
            "service_label": "automatizacion de WhatsApp e Instagram",
            "observed_evidence": ["instagram activo", "reserva por dm"],
        }

        self.assertIn(
            "claim_mode_incorrecto",
            validate_evidence_message(
                "Hola. Vi que perdeis citas por Instagram y os conviene automatizarlo ya. "
                "Â¿Te enseÃ±o la idea?",
                diagnosis,
            ),
        )
        self.assertEqual(
            validate_evidence_message(
                "Hola. Vi vuestro Instagram y me pregunte si os ayudaria ordenar las reservas "
                "que entran por DM y WhatsApp. Â¿Te enseÃ±o la idea?",
                diagnosis,
            ),
            [],
        )

    @patch("cerebro_ia._generar")
    def test_cerebro_regenerates_when_evidence_guard_detects_false_missing_web_claim(self, generate):
        generate.side_effect = [
            (
                "Hola. No encontré vuestra web oficial y pensé una landing para captar reservas. "
                "¿Te la enseño?",
                "groq:test",
            ),
            (
                "Hola. Vi vuestra web y me pregunté si os ayudaría una landing más clara "
                "para convertir reservas. ¿Te enseño la idea?",
                "groq:test",
            ),
        ]

        result = cerebro_ia.mensaje_whatsapp(
            "Hotel Aurora",
            {
                "idioma": "Espanol",
                "ciudad": "Madrid",
                "nicho": "hotel_alojamiento",
                "web_status": "good",
                "evidence": ["web_sin_cta"],
            },
        )

        self.assertEqual(result["quality_errors"], [])
        self.assertEqual(generate.call_count, 2)
        self.assertIn("claim_sin_evidencia", generate.call_args_list[1].args[1])

    @patch("cerebro_ia._generar")
    def test_cerebro_uses_deterministic_fallback_when_evidence_claim_is_unsupported(
        self,
        generate,
    ):
        generate.return_value = (
            "Hola. No encontrÃƒÂ© vuestra web oficial y pensÃƒÂ© una landing para captar reservas. "
            "Ã‚Â¿Te la enseÃƒÂ±o?",
            "groq:test",
        )

        result = cerebro_ia.mensaje_whatsapp(
            "Hotel Aurora",
            {
                "idioma": "Espanol",
                "ciudad": "Madrid",
                "nicho": "hotel_alojamiento",
                "web_status": "good",
            },
        )

        self.assertTrue(result["fallback"])
        self.assertEqual(result["motor"], "plantilla")
        self.assertTrue(result["texto"])
        self.assertEqual(result["quality_errors"], [])
        self.assertNotIn("no encontr", result["texto"].lower())
        self.assertNotIn("claim_sin_evidencia", result["texto"].lower())

    def test_cerebro_does_not_block_restaurant_as_no_target(self):
        # Restaurantes RE-INCLUIDOS: ya no se bloquean como no_target; reciben servicio.
        from service_intelligence import diagnose_offer

        plan = diagnose_offer(
            {
                "idioma": "Espanol",
                "ciudad": "Madrid",
                "nicho": "restaurante",
                "web_status": "unknown",
            }
        )

        self.assertNotEqual(plan.get("diagnosis_service_key"), "no_target")
        self.assertNotEqual(plan.get("service_label"), "")

    @patch("cerebro_ia._generar")
    @patch("cerebro_ia.diagnose_offer")
    def test_whatsapp_prompt_and_guard_share_one_diagnosis(self, diagnose, generate):
        diagnose.return_value = {
            "service_key": "automation_comercial",
            "diagnosis_service_key": "automation_comercial",
            "service_label": "automatizacion comercial concreta",
            "pain_point": "seguimiento manual por confirmar",
            "benefit": "ordenar el seguimiento",
            "cta_asset": "nota breve",
            "avoid": "no afirmar sin evidencia",
            "observed_evidence": ["evidencia observada insuficiente"],
            "claim_mode": "question",
        }
        generate.return_value = (
            "Hola. Vi vuestra presencia online y me preguntaba si os ayudaria ordenar "
            "el seguimiento. ¿Te enseño una nota breve?",
            "groq:test",
        )

        result = cerebro_ia.mensaje_whatsapp(
            "Oficina Norte",
            {"idioma": "Espanol", "ciudad": "Madrid", "nicho": "oficina"},
        )

        self.assertEqual(result["quality_errors"], [])
        self.assertEqual(diagnose.call_count, 1)
        self.assertIn("automatizacion comercial concreta", generate.call_args.args[1])

    @patch("cerebro_ia._generar")
    def test_email_regenerates_when_claim_has_no_evidence(self, generate):
        generate.side_effect = [
            (
                "ASUNTO: Una idea\nCUERPO:\nHola. Como no teneis web, estais perdiendo clientes. "
                "¿Quieres que te prepare una?",
                "groq:test",
            ),
            (
                "ASUNTO: Una pregunta breve\nCUERPO:\nHola. Vi vuestra presencia online y me preguntaba "
                "si os ayudaria ordenar consultas y seguimiento. ¿Te envio una nota breve?",
                "groq:test",
            ),
        ]

        result = cerebro_ia.email(
            "Oficina Norte",
            {"idioma": "Espanol", "ciudad": "Madrid", "nicho": "oficina", "web_status": "unknown"},
        )

        self.assertEqual(generate.call_count, 2)
        self.assertNotIn("no teneis web", result["cuerpo"].lower())


    def test_rejects_mojibake_before_sender_can_type_it(self):
        errors = validate_message(
            "OlÃƒÂ¡. O site nÃƒÂ£o mostra marcaÃƒÂ§ÃƒÂ£o online. Quer ver uma ideia?",
            {"idioma": "Portugues", "web_status": "good"},
        )

        self.assertIn("codificacion_corrupta", errors)


if __name__ == "__main__":
    unittest.main()
