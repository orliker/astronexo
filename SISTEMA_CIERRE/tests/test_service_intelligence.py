# -*- coding: utf-8 -*-

import unittest

from service_intelligence import diagnose_offer


class ServiceIntelligenceTests(unittest.TestCase):
    def test_agency_gets_prospecting_bot_offer(self):
        plan = diagnose_offer({"nicho": "agencia_marketing", "web_status": "good"})

        self.assertIn("busqueda de clientes", plan["service_label"])
        self.assertIn("Apollo", plan["service_label"])
        self.assertIn("maquina comercial", plan["avoid"])

    def test_clinic_gets_whatsapp_agenda_not_web(self):
        plan = diagnose_offer({"nicho": "clinica_medica", "web_status": "good"})

        self.assertIn("WhatsApp", plan["service_label"])
        self.assertIn("agenda", plan["cta_asset"])
        self.assertIn("no hablar de web", plan["avoid"])

    def test_ecommerce_offer_targets_business_owner_not_web_maintainer(self):
        plan = diagnose_offer(
            {
                "nicho": "ecommerce_tienda",
                "web_status": "good",
                "evidence": ["catalogo_sin_checkout", "checkout_manual"],
            }
        )

        self.assertIn("ecommerce", plan["service_label"].lower())
        self.assertIn("ventas", plan["benefit"])
        self.assertIn("direccion", plan["decision_maker"])
        self.assertNotIn("mantenedor web", plan["decision_maker"].lower())


if __name__ == "__main__":
    unittest.main()
