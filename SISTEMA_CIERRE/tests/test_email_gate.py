import unittest

from enviar_email_directo import (
    deduplicate_email_leads,
    email_candidate,
    is_suppressed_email_lead,
)


class EmailGateTests(unittest.TestCase):
    def test_email_rejects_low_ticket(self):
        self.assertFalse(
            email_candidate(
                {
                    "ticket": "bajo",
                    "probability_score": 95,
                    "contact_confidence": 1.0,
                    "email": "contacto@ejemplo.com",
                    "blocks": [],
                }
            )
        )

    def test_email_accepts_strong_medium_ticket(self):
        self.assertTrue(
            email_candidate(
                {
                    "ticket": "medio",
                    "probability_score": 82,
                    "contact_confidence": 0.9,
                    "email": "contacto@ejemplo.com",
                    "blocks": [],
                }
            )
        )

    def test_email_rejects_generic_or_uncertain_contact(self):
        self.assertFalse(
            email_candidate(
                {
                    "ticket": "alto",
                    "probability_score": 90,
                    "contact_confidence": 0.5,
                    "email": "contacto@ejemplo.com",
                    "blocks": [],
                }
            )
        )

    def test_email_accepts_motor_verified_medium_high_lead(self):
        self.assertTrue(
            email_candidate(
                {
                    "ticket": "alto",
                    "probability_score": 52,
                    "legacy_quality_score": 78,
                    "email_verified": True,
                    "contact_confidence": 0.85,
                    "email": "contacto@ejemplo.com",
                    "blocks": ["web_no_confirmada"],
                }
            )
        )

    def test_email_rejects_identity_contradiction_even_with_high_legacy_score(self):
        self.assertFalse(
            email_candidate(
                {
                    "ticket": "alto",
                    "probability_score": 90,
                    "legacy_quality_score": 100,
                    "email_verified": True,
                    "contact_confidence": 1.0,
                    "email": "contacto@ejemplo.com",
                    "blocks": ["identidad_contradictoria"],
                }
            )
        )

    def test_email_suppresses_public_health_and_government_contacts(self):
        self.assertTrue(
            is_suppressed_email_lead(
                {
                    "nombre": "Unidade de Saúde Familiar Saúde Oeste",
                    "email": "contacto@ejemplo.com",
                }
            )
        )
        self.assertTrue(
            is_suppressed_email_lead(
                {
                    "nombre": "Гудзик Сергей",
                    "email": "hello@business.ca",
                    "country": "CA",
                }
            )
        )
        self.assertTrue(
            is_suppressed_email_lead(
                {
                    "nombre": "Ayuntamiento de Ejemplo",
                    "email": "contacto@ejemplo.com",
                }
            )
        )


    def test_email_suppresses_privacy_and_demo_addresses(self):
        self.assertTrue(
            is_suppressed_email_lead(
                {"nombre": "Hotel Ejemplo", "email": "privacy@hotel.example"}
            )
        )
        self.assertTrue(
            is_suppressed_email_lead(
                {"nombre": "Despacho Ejemplo", "email": "contacto@ejemplo.com"}
            )
        )
        self.assertTrue(
            is_suppressed_email_lead(
                {"nombre": "Empresa Ejemplo", "email": "contacto@ejemplo.com"}
            )
        )
        self.assertTrue(
            is_suppressed_email_lead(
                {
                    "nombre": "Centro Médico de Especialidades",
                    "email": "contacto@ejemplo.com",
                }
            )
        )
        self.assertTrue(
            is_suppressed_email_lead(
                {
                    "nombre": "Campo Municipal de Fútbol",
                    "email": "contacto@ejemplo.com",
                }
            )
        )

    def test_email_suppresses_big_brand_and_service_mailboxes(self):
        self.assertTrue(
            is_suppressed_email_lead(
                {
                    "nombre": "Adolfo Dominguez",
                    "email": "contacto@ejemplo.com",
                }
            )
        )
        self.assertTrue(
            is_suppressed_email_lead(
                {
                    "nombre": "Canada Computers",
                    "email": "contacto@ejemplo.com",
                    "country": "CA",
                }
            )
        )
        self.assertTrue(
            is_suppressed_email_lead(
                {
                    "nombre": "Unknown Branded Location",
                    "email": "hello@location.ca",
                    "is_chain": True,
                }
            )
        )
        self.assertTrue(
            is_suppressed_email_lead(
                {
                    "nombre": "Padel Nuestro",
                    "email": "contacto@ejemplo.com",
                }
            )
        )

    def test_email_candidates_are_unique_by_mailbox(self):
        leads = [
            {"nombre": "Primero", "email": "contacto@ejemplo.com", "_prob": 90},
            {"nombre": "Duplicado", "email": "contacto@ejemplo.com", "_prob": 80},
            {"nombre": "Segundo", "email": "contacto@ejemplo.com", "_prob": 70},
        ]

        unique = deduplicate_email_leads(leads)

        self.assertEqual([lead["nombre"] for lead in unique], ["Primero", "Segundo"])


if __name__ == "__main__":
    unittest.main()
