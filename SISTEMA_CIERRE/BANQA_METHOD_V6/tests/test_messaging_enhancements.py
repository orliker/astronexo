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


def _single_evidence_profile() -> BanqaProfile:
    """A profile with exactly one usable evidence (plus one below threshold)."""
    return BanqaProfile(
        lead_id="lead_single_001",
        company_name="Estudio Lumen",
        state="ENVIAR_HOY",
        score=83,
        angle="visual_premium_and_web_gap",
        recommended_channel="email",
        evidence=(
            Evidence(
                evidence_id="single_001",
                kind="official_web",
                text="La web muestra una direccion de arte cuidada y un catalogo amplio.",
                safe_claim="La web muestra un enfoque visual premium y un catalogo amplio.",
                source_url="https://example.com/estudio-lumen",
                confidence=0.9,
                observed_at="2026-06-19T09:30:00+01:00",
            ),
            Evidence(
                evidence_id="single_low",
                kind="instagram_profile",
                text="El perfil tiene poca actividad reciente.",
                safe_claim="El perfil tiene poca actividad reciente.",
                source_url="https://example.com/estudio-lumen/ig",
                confidence=0.4,
                observed_at="2026-06-19T09:31:00+01:00",
            ),
        ),
        preview_recommended=True,
    )


class RicherEvidenceTests(unittest.TestCase):
    def test_email_combines_two_distinct_evidences_when_available(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())

        draft = generate_email(profile)

        # The default fixture has two usable, distinct evidences.
        self.assertEqual(len(draft.evidence_ids), 2)
        self.assertEqual(set(draft.evidence_ids), {"ev_001", "ev_002"})
        evidence_by_id = {item.evidence_id: item for item in profile.evidence}
        for evidence_id in draft.evidence_ids:
            self.assertIn(evidence_by_id[evidence_id].safe_claim, draft.body)

    def test_email_with_two_evidences_respects_word_limit(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())

        for language in ("es", "pt-pt", "en"):
            with self.subTest(language=language):
                draft = generate_email(profile, language=language)
                self.assertGreaterEqual(len(draft.body.split()), 70)
                self.assertLessEqual(len(draft.body.split()), 120)

    def test_email_falls_back_to_single_evidence_when_only_one_usable(self) -> None:
        profile = _single_evidence_profile()

        draft = generate_email(profile)

        self.assertEqual(draft.evidence_ids, ("single_001",))
        self.assertNotIn("single_low", draft.evidence_ids)

    def test_whatsapp_and_instagram_stay_single_evidence_and_short(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())

        whatsapp = generate_whatsapp(profile)
        instagram = generate_instagram(profile)

        self.assertEqual(len(whatsapp.evidence_ids), 1)
        self.assertEqual(len(instagram.evidence_ids), 1)
        self.assertLessEqual(len(whatsapp.body), 300)


class EnglishVariantTests(unittest.TestCase):
    def _assert_uses_real_evidence(self, draft: MessageDraft, profile: BanqaProfile) -> None:
        evidence_by_id = {item.evidence_id: item for item in profile.evidence}
        self.assertTrue(draft.evidence_ids)
        self.assertTrue(set(draft.evidence_ids).issubset(evidence_by_id))
        self.assertTrue(
            any(evidence_by_id[eid].safe_claim in draft.body for eid in draft.evidence_ids)
        )

    def _assert_no_placeholders_or_ai_language(self, text: str) -> None:
        lowered = text.lower()
        for banned in ("[name]", "{company}", "chatgpt", "i am an ai", "language model"):
            self.assertNotIn(banned, lowered)

    def test_generate_email_english_pattern_and_soft_exit(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())

        draft = generate_email(profile, language="en")

        self.assertEqual(draft.channel, "email")
        self.assertEqual(draft.language, "en")
        self.assertIsNotNone(draft.subject)
        self.assertGreaterEqual(len(draft.subject.split()), 3)
        self.assertLessEqual(len(draft.subject.split()), 6)
        self.assertGreaterEqual(len(draft.body.split()), 70)
        self.assertLessEqual(len(draft.body.split()), 120)
        self.assertIsNotNone(draft.preview)
        self.assertIn("if it's not the right time, no worries", draft.body.lower())
        self.assertIn("astronexo studio", draft.body.lower())
        self.assertNotIn("urgent", draft.body.lower())
        self._assert_uses_real_evidence(draft, profile)
        self._assert_no_placeholders_or_ai_language(draft.subject)
        self._assert_no_placeholders_or_ai_language(draft.body)

    def test_generate_email_english_omits_preview_when_not_ready(self) -> None:
        profile = replace(BanqaProfile.from_dict(profile_payload()), preview_recommended=False)

        draft = generate_email(profile, language="en")

        self.assertIsNone(draft.preview)
        self.assertNotIn("preview", draft.body.lower())

    def test_generate_whatsapp_english_is_shorter_than_email_one_question(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())

        email_draft = generate_email(profile, language="en")
        whatsapp_draft = generate_whatsapp(profile, language="en")

        self.assertEqual(whatsapp_draft.channel, "whatsapp")
        self.assertEqual(whatsapp_draft.language, "en")
        self.assertIsNone(whatsapp_draft.preview)
        self.assertLess(len(whatsapp_draft.body), len(email_draft.body))
        self.assertLessEqual(len(whatsapp_draft.body), 300)
        self.assertLessEqual(len(whatsapp_draft.body.splitlines()), 4)
        self.assertEqual(whatsapp_draft.body.count("?"), 1)
        self._assert_uses_real_evidence(whatsapp_draft, profile)
        self._assert_no_placeholders_or_ai_language(whatsapp_draft.body)

    def test_generate_instagram_english_references_visual_and_grounded(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())

        instagram_draft = generate_instagram(profile, language="en")

        self.assertEqual(instagram_draft.channel, "instagram")
        self.assertEqual(instagram_draft.language, "en")
        self.assertGreaterEqual(len(instagram_draft.body), 180)
        self.assertLessEqual(len(instagram_draft.body), 320)
        self.assertTrue(
            any(word in instagram_draft.body.lower() for word in ("profile", "visual", "website"))
        )
        self._assert_uses_real_evidence(instagram_draft, profile)
        self._assert_no_placeholders_or_ai_language(instagram_draft.body)

    def test_english_channels_keep_evidence_grounding(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())

        drafts = (
            generate_email(profile, language="en"),
            generate_whatsapp(profile, language="en"),
            generate_instagram(profile, language="en"),
        )
        for draft in drafts:
            with self.subTest(channel=draft.channel):
                self.assertEqual(draft.language, "en")
                self._assert_uses_real_evidence(draft, profile)
                self._assert_no_placeholders_or_ai_language(draft.body)

    def test_unsupported_language_still_rejected(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())
        with self.assertRaises(ValueError):
            generate_email(profile, language="fr")


if __name__ == "__main__":
    unittest.main()
