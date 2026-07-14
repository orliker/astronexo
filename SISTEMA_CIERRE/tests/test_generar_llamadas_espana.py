# -*- coding: utf-8 -*-

import unittest
from unittest.mock import patch

import generar_llamadas_espana as calls


class SpainCallListTests(unittest.TestCase):
    def test_accepts_restaurant_rejects_portugal(self):
        # Restaurantes RE-INCLUIDOS: un restaurante español sin web ahora es apto para
        # llamada (oferta web/visibilidad). Portugal sigue fuera de la lista de España.
        restaurant = {
            "nombre": "Restaurante Sol",
            "nicho": "restaurante",
            "telefono": "34611111111",
            "ubicacion": "Madrid, Espana",
            "ciudad": "Madrid",
            "direccion": "Calle Mayor 1",
            "web_estado": "sin_web",
        }
        portugal = {
            "nombre": "Clinica Porto",
            "nicho": "clinica_medica",
            "telefono": "351912345678",
            "ubicacion": "Porto, Portugal",
        }

        prepared = calls.prepare_call_lead(restaurant, fetch_missing_phone=False)
        self.assertIsNotNone(prepared)
        self.assertIsNone(calls.prepare_call_lead(portugal, fetch_missing_phone=False))

    def test_accepts_spanish_mobile_high_value_lead(self):
        lead = calls.prepare_call_lead(
            {
                "id": "node/1",
                "nombre": "Clinica Norte",
                "nicho": "clinica_medica",
                "telefono": "+34 611 111 111",
                "ubicacion": "Madrid, Espana",
                "ciudad": "Madrid",
                "direccion": "Calle Mayor 1",
                "web_estado": "sin_web",
            },
            fetch_missing_phone=False,
        )

        self.assertIsNotNone(lead)
        self.assertEqual(lead["telefono_llamada"], "34611111111")
        self.assertIn("¿Hablo con", lead["call_monologue"])
        self.assertIn("te pillo bien", lead["call_monologue"])
        self.assertIn("No te llamo para decirte 'arregla la web'", lead["call_monologue"])
        self.assertIn("automatizacion de WhatsApp", lead["call_offer"])
        self.assertIn("Hablar", calls.telegram_text([lead]))
        self.assertNotEqual(lead["nicho"], "restaurante")

    def test_ecommerce_asks_for_business_owner_not_web_technician(self):
        lead = calls.prepare_call_lead(
            {
                "id": "node/2",
                "nombre": "Tienda Norte",
                "nicho": "ecommerce_tienda",
                "telefono": "+34 611 111 112",
                "ubicacion": "Madrid, Espana",
                "ciudad": "Madrid",
                "direccion": "Calle Mayor 2",
                "web_estado": "ok",
                "web": "https://tiendanorte.example",
            },
            fetch_missing_phone=False,
        )

        self.assertIsNotNone(lead)
        self.assertIn("responsable de ventas", lead["call_contact_target"])
        self.assertNotIn("web", lead["call_contact_target"])

    def test_rejects_low_priority_chains(self):
        lead = calls.prepare_call_lead(
            {
                "nombre": "Sunglass Hut",
                "nicho": "optica",
                "telefono": "34647396516",
                "ubicacion": "Madrid, Espana",
                "ciudad": "Madrid",
                "web": "https://www.sunglasshut.com",
            },
            fetch_missing_phone=False,
        )

        self.assertIsNone(lead)

    @patch("generar_llamadas_espana.urllib.request.urlopen")
    def test_can_find_mobile_on_official_web(self, urlopen):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit):
                return b"<html>WhatsApp +34 677 222 333</html>"

        urlopen.return_value = Response()
        phone, source = calls.enrich_phone_from_official_web(
            {"web": "https://clinicanorte.es"}
        )

        self.assertEqual(phone, "34677222333")
        self.assertEqual(source, "https://clinicanorte.es")

    def test_telegram_text_contains_call_sheet(self):
        text = calls.telegram_text(
            [
                {
                    "nombre": "Clinica Norte",
                    "telefono_llamada": "34611111111",
                    "ciudad": "Madrid",
                    "nicho": "clinica_medica",
                    "commercial_priority_score": 80,
                    "web_status": "needs_refresh",
                    "call_strategy": "abrir con mejora",
                    "call_contact_target": "la directora",
                    "call_gatekeeper_line": "Hola, ¿me pasas con la directora?",
                    "call_offer": "bot de prospeccion automatica",
                    "call_offer_reason": "consigue clientes sin trabajo manual",
                    "call_channel": "whatsapp",
                    "call_monologue": "Hola, soy Alex.",
                }
            ]
        )

        self.assertIn("AstroNexo llamadas España", text)
        self.assertIn("+351900000000", text)
        self.assertIn("Canal: whatsapp", text)
        self.assertIn("Hablar con: la directora", text)
        self.assertIn("Ofrecer: bot de prospeccion automatica", text)
        self.assertIn("no por la persona tecnica de la web", text)

    def test_selects_whatsapp_and_normal_phone_mix(self):
        leads = []
        for index in range(8):
            leads.append(
                {
                    "id": f"m/{index}",
                    "nombre": f"Clinica Movil {index}",
                    "nicho": "clinica_medica",
                    "telefono": f"3461111111{index}",
                    "ubicacion": "Madrid, Espana",
                    "ciudad": "Madrid",
                    "direccion": "Calle Mayor 1",
                    "web_estado": "sin_web",
                }
            )
        for index in range(8):
            leads.append(
                {
                    "id": f"f/{index}",
                    "nombre": f"Clinica Fijo {index}",
                    "nicho": "clinica_medica",
                    "telefono": f"3491111111{index}",
                    "ubicacion": "Madrid, Espana",
                    "ciudad": "Madrid",
                    "direccion": "Calle Mayor 1",
                    "web_estado": "sin_web",
                }
            )

        selected, _ = calls.build_call_list(
            leads,
            limit=10,
            min_whatsapp=5,
            min_normal=5,
            fetch_missing_phone=False,
        )

        self.assertEqual(len(selected), 10)
        self.assertGreaterEqual(len([x for x in selected if x["call_channel"] == "whatsapp"]), 5)
        self.assertGreaterEqual(len([x for x in selected if x["call_channel"] == "normal"]), 5)


if __name__ == "__main__":
    unittest.main()
