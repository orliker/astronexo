import unittest

from lead_guard import (
    business_identity,
    critical_blocks,
    deduplicate_leads,
    normalize_phone,
)


class LeadGuardTests(unittest.TestCase):
    def test_normalize_phone_keeps_only_digits(self):
        self.assertEqual(normalize_phone("+34 611 763 411"), "34611763411")

    def test_same_phone_never_survives_twice(self):
        leads = [
            {"nombre": "A", "telefono": "+34 611 763 411", "score": 80},
            {"nombre": "B", "telefono": "34611763411", "score": 92},
        ]

        kept, rejected = deduplicate_leads(leads)

        self.assertEqual([lead["nombre"] for lead in kept], ["B"])
        self.assertEqual(rejected[0]["rechazo"], "telefono_duplicado")

    def test_same_email_never_survives_twice(self):
        leads = [
            {"nombre": "A", "email": "INFO@NEGOCIO.ES", "score": 70},
            {"nombre": "B", "email": "contacto@ejemplo.com", "score": 85},
        ]

        kept, rejected = deduplicate_leads(leads)

        self.assertEqual([lead["nombre"] for lead in kept], ["B"])
        self.assertEqual(rejected[0]["rechazo"], "email_duplicado")

    def test_ambiguous_identity_is_blocked(self):
        lead = {"nombre": "A", "telefono": "", "email": "", "direccion": ""}

        self.assertIn("identidad_ambigua", critical_blocks(lead, set()))

    def test_contacted_phone_is_blocked(self):
        lead = {"nombre": "A", "telefono": "+34 611 763 411"}

        self.assertIn("contactado_previamente", critical_blocks(lead, {"34611763411"}))

    def test_identity_uses_normalized_name_city_and_contact(self):
        lead = {
            "nombre": "Clínica Norte",
            "ciudad": "Madrid",
            "telefono": "+34 611 763 411",
        }

        self.assertEqual(
            business_identity(lead),
            ("clinica norte|madrid", "34611763411", ""),
        )


if __name__ == "__main__":
    unittest.main()
