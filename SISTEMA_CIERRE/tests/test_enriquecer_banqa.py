# -*- coding: utf-8 -*-
"""Tests del enriquecedor BANQA: recupera leads premium sin inflar genéricos."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from enriquecer_banqa import enriquecer
from lead_scoring import score_lead, eligible_for_whatsapp


class TestEnriquecerBanqa(unittest.TestCase):
    def test_premium_con_expansion_sube_score(self):
        lead = {"nombre": "Clínica Dental Sonríe, nueva clínica en Aveiro",
                "nicho": "clinica_medica", "instagram": "sonrie", "tiene_social": True,
                "web_estado": "sin_web", "telefono": "351931879822",
                "contact_confidence": 0.8, "country": "PT"}
        antes = score_lead(dict(lead))
        despues = score_lead(enriquecer(dict(lead)))
        self.assertGreater(despues["probability_score"], antes["probability_score"])
        self.assertGreater(despues["commercial_priority_score"], antes["commercial_priority_score"])

    def test_premium_deriva_senales_reales(self):
        lead = {"nombre": "Inmobiliaria Premium BCN", "nicho": "inmobiliaria_premium",
                "instagram": "x", "tiene_social": True, "web_estado": "mejorable"}
        out = enriquecer(lead)
        self.assertTrue(out.get("premium_positioning"))

    def test_no_inventa_growth_sin_texto(self):
        lead = {"nombre": "Clínica Normal", "nicho": "clinica_medica", "web_estado": "ok"}
        out = enriquecer(lead)
        # sin texto de expansión, NO debe inventar growth_signals
        self.assertFalse(out.get("growth_signals"))

    def test_generico_no_se_infla(self):
        lead = {"nombre": "Bar Pepe", "nicho": "restaurante", "web_estado": "sin_web",
                "telefono": "34600000000", "country": "ES", "contact_confidence": 0.7}
        antes = score_lead(dict(lead))
        despues = score_lead(enriquecer(dict(lead)))
        # un restaurante genérico no debe ganar premium_positioning ni automation falso
        self.assertIsNone(enriquecer(lead).get("premium_positioning"))
        self.assertLessEqual(despues["probability_score"], antes["probability_score"] + 3)

    def test_no_pisa_valores_existentes(self):
        lead = {"nombre": "X", "nicho": "clinica_medica", "premium_positioning": False,
                "web_estado": "sin_web"}
        out = enriquecer(lead)
        self.assertEqual(out.get("premium_positioning"), False)  # respeta lo ya puesto


if __name__ == "__main__":
    unittest.main(verbosity=2)
