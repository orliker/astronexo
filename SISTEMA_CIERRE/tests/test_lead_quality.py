# -*- coding: utf-8 -*-

import unittest

from lead_quality import assess_lead_quality


class LeadQualityTests(unittest.TestCase):
    def test_strong_osm_lead_gets_high_quality_without_blocks(self):
        lead = assess_lead_quality(
            {
                "id": "node/123",
                "nombre": "Clinica Norte Madrid",
                "nicho": "clinica_medica",
                "telefono": "34611111111",
                "email": "contacto@ejemplo.com",
                "web": "https://clinicanorte.es",
                "ciudad": "Madrid",
                "direccion": "Calle Mayor 1",
                "lat": 40.4,
                "lon": -3.7,
                "web_url_verified": "https://clinicanorte.es",
                "web_confidence": 0.92,
            }
        )

        self.assertGreaterEqual(lead["lead_quality_score"], 80)
        self.assertEqual(lead["blocks"], [])
        self.assertIn("web_verificada", lead["lead_quality_reasons"])

    def test_directory_only_result_is_blocked(self):
        lead = assess_lead_quality(
            {
                "nombre": "Restaurante",
                "web": "https://tripadvisor.com/example",
                "ciudad": "",
                "nicho": "",
                "telefono": "",
            }
        )

        self.assertIn("fuente_directorio_sin_contacto", lead["blocks"])
        self.assertIn("calidad_lead_insuficiente", lead["blocks"])
        self.assertIn("web_es_directorio", lead["lead_quality_warnings"])

    def test_phone_without_local_evidence_is_blocked(self):
        lead = assess_lead_quality(
            {
                "nombre": "Tienda Norte",
                "nicho": "ecommerce_tienda",
                "telefono": "34611111111",
                "ciudad": "Madrid",
            }
        )

        self.assertIn("contacto_sin_evidencia_local", lead["blocks"])


if __name__ == "__main__":
    unittest.main()
