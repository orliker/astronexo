import unittest
from datetime import date

from enviar_email_directo import deterministic_email
from message_strategy import validate_email_copy


class EmailCopyTests(unittest.TestCase):
    def test_spanish_email_is_short_clean_and_evidence_safe(self):
        subject, body = deterministic_email(
            {
                "nombre": "Clínica Norte",
                "ciudad": "Madrid",
                "nicho": "clinica_medica",
                "idioma": "Espanol",
            }
        )

        self.assertIn("Clínica Norte", subject)
        self.assertNotIn("**", subject)
        self.assertIn("Clínica Norte", body)
        self.assertIn("Madrid", body)
        self.assertIn("preview", body.lower())
        self.assertNotIn("no encontré", body.lower())
        self.assertNotIn("web lenta", body.lower())
        self.assertLessEqual(len(body), 700)

    def test_portuguese_email_does_not_mix_spanish(self):
        subject, body = deterministic_email(
            {
                "nombre": "Hotel Aurora",
                "ciudad": "Porto",
                "nicho": "hotel_alojamiento",
                "idioma": "Portugues",
            }
        )

        self.assertIn("Hotel Aurora", subject)
        self.assertIn("pre-visualizacao", body)
        self.assertNotIn("¿", body)
        self.assertNotIn("una idea", body.lower())


    def test_saturday_email_is_respectful_and_has_opt_out(self):
        _subject, body = deterministic_email(
            {
                "nombre": "Clínica Norte",
                "ciudad": "Madrid",
                "nicho": "clinica_medica",
                "idioma": "Espanol",
            },
            when=date(2026, 6, 20),
        )

        self.assertIn("sabado", body.lower())
        self.assertIn("no hace falta", body.lower())
        self.assertIn("no vuelvo a escribir", body.lower())
        self.assertLessEqual(len(body), 700)

    def test_email_uses_specific_service_diagnosis(self):
        _subject, body = deterministic_email(
            {
                "nombre": "Clinica Norte",
                "ciudad": "Madrid",
                "nicho": "clinica_medica",
                "idioma": "Espanol",
            }
        )

        self.assertIn("WhatsApp", body)
        self.assertIn("agenda", body.lower())
        self.assertNotIn("presencia online", body.lower())

    def test_english_email_guard_rejects_spanish_or_portuguese_fragments(self):
        lead = {"idioma": "English"}
        self.assertIn(
            "idioma_mezclado",
            validate_email_copy("A practical idea", "Hello. Hola, vimos vuestra tienda y queremos ayudaros con una preview concreta.", lead),
        )
        self.assertEqual(
            validate_email_copy(
                "A practical idea",
                "Hello. I noticed a possible friction in the booking path. I can prepare a short, specific preview showing how I would simplify the next step for potential customers. Would you like me to send it?",
                lead,
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
