# -*- coding: utf-8 -*-
"""Coherencia oferta-evidencia y anti-plantilla (feedback del usuario 2026-07-13)."""
import unittest

from message_guard import validate_message
from service_intelligence import diagnose_offer


WALK_IN_LEAD = {
    "idioma": "Espanol",
    "web_status": "unknown",
    "nicho": "restaurante",
    "profile_clue": "cocina non-stop, no reservas, barra walk-in",
    "evidence": ["instagram_activo"],
}


class CoherenciaOfertaTests(unittest.TestCase):
    def test_walk_in_nunca_recibe_oferta_de_reservas(self):
        diagnosis = diagnose_offer(WALK_IN_LEAD)
        self.assertEqual(diagnosis["diagnosis_service_key"], "menu_qr_experiencia")

    def test_no_hacemos_reservas_tambien_se_detecta(self):
        lead = {
            **WALK_IN_LEAD,
            "web_status": "good",
            "profile_clue": "Cocina abierta. No hacemos reservas.",
        }
        diagnosis = diagnose_offer(lead)
        self.assertEqual(diagnosis["diagnosis_service_key"], "menu_qr_experiencia")

    def test_restaurante_con_web_no_presupone_reservas(self):
        diagnosis = diagnose_offer({
            "nicho": "restaurante",
            "web_status": "good",
            "evidence": ["instagram_activo"],
        })
        self.assertEqual(diagnosis["diagnosis_service_key"], "menu_qr_experiencia")

    def test_reservas_solo_con_evidencia_positiva(self):
        diagnosis = diagnose_offer({
            "nicho": "restaurante",
            "web_status": "good",
            "evidence": ["reserva_por_dm"],
        })
        self.assertEqual(diagnosis["diagnosis_service_key"], "whatsapp_instagram")

    def test_guard_bloquea_mensaje_de_reservas_a_walk_in(self):
        message = (
            "Hola, Cantina Machito. Vi vuestro perfil y me encantó la propuesta. "
            "Podríamos automatizar las reservas que entran por Instagram para que "
            "no se pierda ninguna. ¿Te enseño una demo montada para vosotros?"
        )
        errors = validate_message(message, WALK_IN_LEAD)
        self.assertIn("oferta_reservas_a_negocio_walk_in", errors)

    def test_guard_permite_oferta_de_carta_qr_a_walk_in(self):
        message = (
            "Hola, Cantina Machito. Me encantó el ritmo de la barra y la cocina sin pausa. "
            "Con una carta digital cada mesa ve los platos al día y pide más fácil, sin "
            "cargar al personal. ¿Te enseño una demo con vuestra propia carta?"
        )
        errors = validate_message(message, WALK_IN_LEAD)
        self.assertNotIn("oferta_reservas_a_negocio_walk_in", errors)


class AntiPlantillaTests(unittest.TestCase):
    def test_guard_bloquea_preview_fingida_y_perdida_generica(self):
        errors = validate_message(
            "Hola, soy Alex. Se os escapan clientes y hemos preparado una demo. "
            "¿Te la enseño?",
            {"idioma": "Espanol", "web_status": "unknown", "evidence": []},
        )
        self.assertIn("muletilla_generica", errors)
        self.assertIn("preview_fingida", errors)

    def test_guard_bloquea_operacion_social_inventada(self):
        errors = validate_message(
            "Hola, soy Alex. Tenéis mucho movimiento en Instagram y se os acumulan "
            "las consultas. Puedo preparar una muestra. ¿Os la envío?",
            {"idioma": "Espanol", "web_status": "unknown", "evidence": []},
        )
        self.assertIn("actividad_social_no_verificada", errors)
        self.assertIn("operacion_manual_no_verificada", errors)

    def test_guard_bloquea_urls(self):
        errors = validate_message(
            "Hola, vi vuestra web https://ejemplo.com y una mejora clara de conversión. "
            "¿Te enseño una demo preparada para vosotros?",
            {"idioma": "Espanol", "web_status": "needs_refresh"},
        )
        self.assertIn("url_en_mensaje", errors)

    def test_guard_bloquea_muletilla_generica(self):
        errors = validate_message(
            "Hola, vuestra web puede estar dejando escapar pedidos cada semana. "
            "¿Te enseño una demo del checkout preparada para vosotros?",
            {"idioma": "Espanol", "web_status": "good"},
        )
        self.assertIn("muletilla_generica", errors)

    def test_guard_bloquea_evidencia_cruda_pegada(self):
        errors = validate_message(
            "Hola, vi el perfil: horario 11-24, cocina non-stop, no reservas, barra walk. "
            "¿Te enseño una demo de carta digital para vosotros?",
            WALK_IN_LEAD,
        )
        self.assertIn("evidencia_cruda_pegada", errors)


if __name__ == "__main__":
    unittest.main()
