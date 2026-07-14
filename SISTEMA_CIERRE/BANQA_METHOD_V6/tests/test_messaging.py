from __future__ import annotations

import unittest
from dataclasses import replace

from BANQA_METHOD_V6.banqa_method.messaging import (
    generate_email,
    generate_instagram,
    generate_whatsapp,
)
from BANQA_METHOD_V6.banqa_method.models import BanqaProfile, Evidence, MessageDraft
from BANQA_METHOD_V6.tests.fixtures import profile_payload


def _profile_with_state(state: str) -> BanqaProfile:
    payload = profile_payload()
    payload["state"] = state
    return BanqaProfile.from_dict(payload)


def _profile_without_usable_evidence() -> BanqaProfile:
    return BanqaProfile(
        lead_id="lead_low_evidence",
        company_name="Atelier Nova",
        state="ENVIAR_HOY",
        score=81,
        angle="visual_premium_and_web_gap",
        recommended_channel="email",
        evidence=(
            Evidence(
                evidence_id="ev_low_001",
                kind="official_web",
                text="La web existe pero la seÃ±al es demasiado dÃ©bil.",
                safe_claim="La web existe pero la seÃ±al es demasiado dÃ©bil.",
                source_url="https://example.com/atelier-nova",
                confidence=0.45,
                observed_at="2026-06-19T09:30:00+01:00",
            ),
        ),
        preview_recommended=False,
    )


def _profile_pt() -> BanqaProfile:
    return BanqaProfile(
        lead_id="lead_pt_001",
        company_name="Casa Prisma",
        state="ENVIAR_HOY",
        score=86,
        angle="visual_premium_and_web_gap",
        recommended_channel="instagram",
        evidence=(
            Evidence(
                evidence_id="pt_001",
                kind="official_web",
                text="O site mostra direÃ§Ã£o de arte cuidada e uma apresentaÃ§Ã£o visual consistente.",
                safe_claim="O site mostra uma apresentaÃ§Ã£o visual consistente.",
                source_url="https://example.pt/casa-prisma",
                confidence=0.91,
                observed_at="2026-06-19T10:00:00+01:00",
            ),
            Evidence(
                evidence_id="pt_002",
                kind="instagram_profile",
                text="O perfil de Instagram mantÃ©m uma linguagem visual premium.",
                safe_claim="O perfil de Instagram mantÃ©m uma linguagem visual premium.",
                source_url="https://example.pt/casa-prisma/instagram",
                confidence=0.88,
                observed_at="2026-06-19T10:03:00+01:00",
            ),
        ),
        preview_recommended=True,
        notes="Perfil PT-PT para validar copy multilÃ­ngue.",
    )


class MessagingGenerationTests(unittest.TestCase):
    def _assert_uses_real_evidence(self, draft: MessageDraft, profile: BanqaProfile) -> None:
        evidence_by_id = {item.evidence_id: item for item in profile.evidence}
        self.assertTrue(draft.evidence_ids)
        self.assertTrue(set(draft.evidence_ids).issubset(evidence_by_id))
        self.assertTrue(
            any(evidence_by_id[evidence_id].safe_claim in draft.body for evidence_id in draft.evidence_ids)
        )

    def _assert_no_placeholders_or_ai_language(self, text: str) -> None:
        lowered = text.lower()
        for banned in ("[name]", "{company}", "chatgpt", "inteligencia artificial", "sou uma ia", "i am an ai"):
            self.assertNotIn(banned, lowered)

    def test_generate_email_builds_specific_spanish_copy_with_preview_gate_and_soft_exit(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())

        draft = generate_email(profile)

        self.assertEqual(draft.channel, "email")
        self.assertEqual(draft.language, "es")
        self.assertIsNotNone(draft.subject)
        self.assertGreaterEqual(len(draft.subject.split()), 3)
        self.assertLessEqual(len(draft.subject.split()), 6)
        self.assertGreaterEqual(len(draft.body.split()), 70)
        self.assertLessEqual(len(draft.body.split()), 120)
        self.assertIsNotNone(draft.preview)
        self.assertIn("si no es el momento, no pasa nada", draft.body.lower())
        self.assertNotIn("agenda", draft.body.lower())
        self.assertNotIn("urgente", draft.body.lower())
        self._assert_uses_real_evidence(draft, profile)
        self._assert_no_placeholders_or_ai_language(draft.subject)
        self._assert_no_placeholders_or_ai_language(draft.preview or "")
        self._assert_no_placeholders_or_ai_language(draft.body)

    def test_generate_email_omits_preview_when_profile_is_not_preview_ready(self) -> None:
        profile = replace(BanqaProfile.from_dict(profile_payload()), preview_recommended=False)

        draft = generate_email(profile)

        self.assertIsNone(draft.preview)
        self.assertNotIn("preview", draft.body.lower())
        self.assertNotIn("previsualización", draft.body.lower())

    def test_generate_whatsapp_is_shorter_than_email_with_one_question_and_real_evidence(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())

        email_draft = generate_email(profile)
        whatsapp_draft = generate_whatsapp(profile)

        self.assertEqual(whatsapp_draft.channel, "whatsapp")
        self.assertIsNone(whatsapp_draft.preview)
        self.assertLess(len(whatsapp_draft.body), len(email_draft.body))
        self.assertLessEqual(len(whatsapp_draft.body), 300)
        self.assertLessEqual(len(whatsapp_draft.body.splitlines()), 4)
        self.assertEqual(whatsapp_draft.body.count("?"), 1)
        self.assertNotEqual(whatsapp_draft.body, email_draft.body)
        self.assertNotIn("agenda", whatsapp_draft.body.lower())
        self._assert_uses_real_evidence(whatsapp_draft, profile)
        self._assert_no_placeholders_or_ai_language(whatsapp_draft.body)

    def test_generate_instagram_stays_distinct_and_references_visual_profile_when_instagram_evidence_exists(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())

        whatsapp_draft = generate_whatsapp(profile)
        instagram_draft = generate_instagram(profile)

        self.assertEqual(instagram_draft.channel, "instagram")
        self.assertGreaterEqual(len(instagram_draft.body), 180)
        self.assertLessEqual(len(instagram_draft.body), 320)
        self.assertNotEqual(instagram_draft.body, whatsapp_draft.body)
        self.assertTrue(
            any(word in instagram_draft.body.lower() for word in ("perfil", "visual", "instagram", "feed"))
        )
        self.assertNotIn("urgente", instagram_draft.body.lower())
        self._assert_uses_real_evidence(instagram_draft, profile)
        self._assert_no_placeholders_or_ai_language(instagram_draft.body)

    def test_generators_block_non_enviar_hoy_and_profiles_without_usable_evidence(self) -> None:
        invalid_profiles = (
            _profile_with_state("GUARDAR"),
            _profile_with_state("DESCARTAR"),
            _profile_without_usable_evidence(),
        )

        for profile in invalid_profiles:
            for generator in (generate_email, generate_whatsapp, generate_instagram):
                with self.subTest(state=profile.state, generator=generator.__name__):
                    with self.assertRaises(ValueError):
                        generator(profile)

    def test_generators_support_pt_pt_without_losing_evidence_grounding(self) -> None:
        profile = _profile_pt()

        drafts = (
            generate_email(profile, language="pt-pt"),
            generate_whatsapp(profile, language="pt-pt"),
            generate_instagram(profile, language="pt-pt"),
        )

        for draft in drafts:
            with self.subTest(channel=draft.channel):
                self.assertEqual(draft.language, "pt-pt")
                self._assert_uses_real_evidence(draft, profile)
                self._assert_no_placeholders_or_ai_language(draft.body)


if __name__ == "__main__":
    unittest.main()
