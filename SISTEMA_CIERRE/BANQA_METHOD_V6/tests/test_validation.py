import unittest
from dataclasses import replace

from BANQA_METHOD_V6.banqa_method.models import BanqaProfile, Evidence, MessageDraft
from BANQA_METHOD_V6.banqa_method.validation import validate_batch, validate_draft


def profile(preview=True):
    return BanqaProfile(
        lead_id="lead_validation",
        company_name="Estudio Norte",
        state="ENVIAR_HOY",
        score=84,
        angle="web_mismatch_and_multi_service",
        recommended_channel="email",
        evidence=(
            Evidence(
                evidence_id="ev_web",
                kind="official_web",
                text="La web presenta tienda y proyectos en recorridos separados.",
                safe_claim="La web presenta tienda y proyectos como líneas diferenciadas.",
                source_url="https://example.com/estudio-norte",
                confidence=0.9,
                observed_at="2026-06-19T10:00:00+01:00",
            ),
        ),
        preview_recommended=preview,
        evidence_quality=0.9,
        web_mismatch_signal=0.9,
        multi_service_signal=1.0,
        outreach_angle="web_mismatch_and_multi_service",
    )


class ValidationTests(unittest.TestCase):
    def test_accepts_grounded_non_generic_draft(self):
        draft = MessageDraft(
            channel="email",
            subject="Tienda y proyectos de Estudio Norte",
            body=(
                "Hola, vi que La web presenta tienda y proyectos como líneas diferenciadas. "
                "Ahí hay una oportunidad para ordenar ambos recorridos y facilitar consultas. "
                "Soy Alex, de AstroNexo Studio, y trabajo experiencias digitales para marcas "
                "que necesitan explicar mejor varias líneas de negocio sin perder su identidad. "
                "Puedo preparar una dirección visual breve para que valoréis cómo unir tienda, "
                "proyectos y contacto en un recorrido más claro. Si ahora no encaja, me lo "
                "decís y no insisto; la idea es que podáis verla antes de decidir nada."
            ),
            evidence_ids=("ev_web",),
            preview="Dirección visual de tienda y proyectos.",
            language="es",
        )
        self.assertEqual(validate_draft(draft, profile()), [])

    def test_rejects_unknown_evidence_and_unsupported_claim(self):
        draft = MessageDraft(
            channel="whatsapp",
            body=(
                "Hola\nVuestra web pierde muchos clientes cada día.\n"
                "¿Te envío una idea?"
            ),
            evidence_ids=("ev_missing",),
            language="es",
        )
        errors = validate_draft(draft, profile())
        self.assertIn("unknown_evidence_id", errors)
        self.assertIn("missing_safe_claim", errors)

    def test_rejects_generic_placeholder_and_aggressive_cta(self):
        draft = MessageDraft(
            channel="whatsapp",
            body=(
                "Hola [nombre]\nPotencia tu negocio con soluciones innovadoras.\n"
                "Agenda una llamada hoy."
            ),
            evidence_ids=("ev_web",),
            language="es",
        )
        errors = validate_draft(draft, profile())
        self.assertIn("placeholder", errors)
        self.assertIn("generic_marketing_language", errors)
        self.assertIn("aggressive_cta", errors)

    def test_rejects_preview_when_profile_is_not_eligible(self):
        draft = MessageDraft(
            channel="email",
            subject="Tienda y proyectos",
            body=(
                "La web presenta tienda y proyectos como líneas diferenciadas. "
                "Puedo preparar una preview para enseñarla."
            ),
            evidence_ids=("ev_web",),
            preview="Preview visual",
            language="es",
        )
        self.assertIn(
            "preview_not_allowed",
            validate_draft(draft, replace(profile(), preview_recommended=False)),
        )

    def test_batch_rejects_semantically_repeated_channel_copy(self):
        base = (
            "La web presenta tienda y proyectos como líneas diferenciadas. "
            "Puedo compartir una idea breve sin compromiso."
        )
        drafts = (
            MessageDraft(
                channel="email",
                subject="Tienda y proyectos",
                body=base,
                evidence_ids=("ev_web",),
                language="es",
            ),
            MessageDraft(
                channel="instagram",
                body=base,
                evidence_ids=("ev_web",),
                language="es",
            ),
        )
        errors = validate_batch(drafts, profile())
        self.assertIn("duplicate_channel_copy", errors["instagram"])


if __name__ == "__main__":
    unittest.main()
