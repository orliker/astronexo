from __future__ import annotations

import unittest

from BANQA_METHOD_V6.banqa_method.enrichment import enrich_lead
from BANQA_METHOD_V6.banqa_method.models import BanqaProfile, Evidence
from BANQA_METHOD_V6.banqa_method.scoring import score_profile


def _evidence(evidence_id: str, confidence: float) -> Evidence:
    return Evidence(
        evidence_id=evidence_id,
        kind="official_web",
        text=f"Evidence {evidence_id} documents a real commercial signal.",
        safe_claim=f"Evidence {evidence_id} documents a real commercial signal.",
        source_url=f"https://example.test/{evidence_id}",
        confidence=confidence,
        observed_at="2026-06-19T12:00:00+01:00",
    )


class ScoringTests(unittest.TestCase):
    def test_score_profile_marks_a_high_banqa_lead_as_enviar_hoy(self) -> None:
        profile = enrich_lead(
            {
                "lead_id": "lead_banqa_high",
                "company_name": "Studio Aurora",
                "website_url": "https://example.test/studio-aurora",
                "instagram_url": "https://example.test/studio-aurora/instagram",
                "observed_at": "2026-06-19T10:00:00+01:00",
                "brand_visual_style": "editorial premium",
                "services": ["branding", "web design", "editorial production"],
                "expansion_note": "The business announces a new Lisbon studio opening in September.",
                "web_gap_note": (
                    "The Instagram presence feels premium while the official site still uses a generic "
                    "contact-first structure with no portfolio journey."
                ),
                "testimonials_count": 12,
                "booking_url": "https://example.test/studio-aurora/book",
                "contact_role": "Founder",
                "contact_email": "luna@studioaurora.test",
                "evidence_packets": [
                    {
                        "kind": "official_web",
                        "text": "The official site highlights editorial photography and art direction.",
                        "safe_claim": "The official site highlights editorial photography and art direction.",
                        "source_url": "https://example.test/studio-aurora",
                        "confidence": 0.95,
                        "observed_at": "2026-06-19T10:00:00+01:00",
                        "signals": ["premium_visual_fit"],
                    },
                    {
                        "kind": "official_services",
                        "text": "The services page lists branding, web design and editorial production.",
                        "safe_claim": "The services page lists branding, web design and editorial production.",
                        "source_url": "https://example.test/studio-aurora/services",
                        "confidence": 0.91,
                        "observed_at": "2026-06-19T10:03:00+01:00",
                        "signals": ["multi_service_signal"],
                    },
                ],
            }
        )

        scored = score_profile(profile)

        self.assertIsInstance(scored, BanqaProfile)
        self.assertIsNot(scored, profile)
        self.assertEqual(profile.state, "GUARDAR")
        self.assertEqual(profile.score, 0)
        self.assertFalse(profile.preview_recommended)
        self.assertEqual(scored.score, 82)
        self.assertEqual(scored.state, "ENVIAR_HOY")
        self.assertTrue(scored.preview_recommended)

    def test_score_profile_discards_a_generic_low_signal_lead(self) -> None:
        profile = enrich_lead(
            {
                "lead_id": "lead_generic_low",
                "company_name": "Generic House",
                "observed_at": "2026-06-19T11:00:00+01:00",
            }
        )

        scored = score_profile(profile)

        self.assertEqual(scored.score, 0)
        self.assertEqual(scored.state, "DESCARTAR")
        self.assertFalse(scored.preview_recommended)

    def test_score_profile_keeps_an_attractive_but_under_documented_lead_in_guardar(self) -> None:
        profile = BanqaProfile(
            lead_id="lead_attractive_thin_evidence",
            company_name="Maison Atlas",
            state="GUARDAR",
            score=0,
            angle="premium_visual_and_web_gap",
            recommended_channel="email",
            evidence=(_evidence("ev_001", 0.65),),
            preview_recommended=False,
            premium_visual_fit=0.95,
            expansion_signal=0.8,
            web_mismatch_signal=0.9,
            multi_service_signal=1.0,
            trust_signal=0.7,
            conversion_signal=0.8,
            access_signal=0.8,
            evidence_quality=0.65,
        )

        scored = score_profile(profile)

        self.assertEqual(scored.score, 77)
        self.assertEqual(scored.state, "GUARDAR")
        self.assertFalse(scored.preview_recommended)

    def test_score_profile_requires_preview_gate_thresholds(self) -> None:
        profile = BanqaProfile(
            lead_id="lead_preview_gate",
            company_name="Casa Prisma",
            state="GUARDAR",
            score=0,
            angle="premium_visual_and_web_gap",
            recommended_channel="email",
            evidence=(
                _evidence("ev_010", 0.74),
                _evidence("ev_011", 0.74),
            ),
            preview_recommended=False,
            premium_visual_fit=0.95,
            expansion_signal=0.8,
            web_mismatch_signal=0.9,
            multi_service_signal=1.0,
            trust_signal=0.7,
            conversion_signal=0.8,
            access_signal=0.8,
            evidence_quality=0.74,
        )

        scored = score_profile(profile)

        self.assertEqual(scored.score, 79)
        self.assertEqual(scored.state, "ENVIAR_HOY")
        self.assertFalse(scored.preview_recommended)

    def test_score_profile_penalizes_low_evidence_quality_in_final_score(self) -> None:
        high_quality_profile = BanqaProfile(
            lead_id="lead_quality_high",
            company_name="Maison Atlas",
            state="GUARDAR",
            score=0,
            angle="premium_visual_and_web_gap",
            recommended_channel="email",
            evidence=(
                _evidence("ev_020", 0.95),
                _evidence("ev_021", 0.95),
            ),
            preview_recommended=False,
            premium_visual_fit=0.95,
            expansion_signal=0.8,
            web_mismatch_signal=0.9,
            multi_service_signal=1.0,
            trust_signal=0.7,
            conversion_signal=0.8,
            access_signal=0.8,
            evidence_quality=0.95,
            outreach_angle="premium_visual_and_web_gap",
        )
        low_quality_profile = BanqaProfile(
            lead_id="lead_quality_low",
            company_name="Maison Atlas",
            state="GUARDAR",
            score=0,
            angle="premium_visual_and_web_gap",
            recommended_channel="email",
            evidence=(
                _evidence("ev_022", 0.4),
                _evidence("ev_023", 0.4),
            ),
            preview_recommended=False,
            premium_visual_fit=0.95,
            expansion_signal=0.8,
            web_mismatch_signal=0.9,
            multi_service_signal=1.0,
            trust_signal=0.7,
            conversion_signal=0.8,
            access_signal=0.8,
            evidence_quality=0.4,
            outreach_angle="premium_visual_and_web_gap",
        )

        high_quality_scored = score_profile(high_quality_profile)
        low_quality_scored = score_profile(low_quality_profile)

        self.assertEqual(high_quality_scored.score, 85)
        self.assertEqual(low_quality_scored.score, 71)
        self.assertLess(low_quality_scored.score, high_quality_scored.score)
        self.assertEqual(high_quality_scored.state, "ENVIAR_HOY")
        self.assertEqual(low_quality_scored.state, "GUARDAR")

    def test_score_profile_critical_blocks_force_descartar(self) -> None:
        profile = BanqaProfile(
            lead_id="lead_blocked",
            company_name="Studio Aurora",
            state="GUARDAR",
            score=0,
            angle="premium_visual_and_web_gap",
            recommended_channel="email",
            evidence=(
                _evidence("ev_030", 0.9),
                _evidence("ev_031", 0.9),
            ),
            preview_recommended=False,
            premium_visual_fit=0.95,
            expansion_signal=0.8,
            web_mismatch_signal=0.9,
            multi_service_signal=1.0,
            trust_signal=0.7,
            conversion_signal=0.8,
            access_signal=0.8,
            evidence_quality=0.9,
            outreach_angle="premium_visual_and_web_gap",
            critical_blocks=("explicit_do_not_contact",),
        )

        scored = score_profile(profile)

        self.assertEqual(scored.state, "DESCARTAR")
        self.assertFalse(scored.preview_recommended)

    def test_score_profile_requires_specific_outreach_angle_for_enviar_hoy(self) -> None:
        profile = BanqaProfile(
            lead_id="lead_vague_angle",
            company_name="Studio Aurora",
            state="GUARDAR",
            score=0,
            angle="branding",
            recommended_channel="email",
            evidence=(
                _evidence("ev_040", 0.92),
                _evidence("ev_041", 0.92),
            ),
            preview_recommended=False,
            premium_visual_fit=0.95,
            expansion_signal=0.8,
            web_mismatch_signal=0.9,
            multi_service_signal=1.0,
            trust_signal=0.7,
            conversion_signal=0.8,
            access_signal=0.8,
            evidence_quality=0.92,
            outreach_angle="branding",
        )

        scored = score_profile(profile)

        self.assertEqual(scored.score, 84)
        self.assertEqual(scored.state, "GUARDAR")
        self.assertFalse(scored.preview_recommended)

    def test_score_profile_preview_stays_false_without_web_mismatch_expansion_or_multi_service(self) -> None:
        profile = BanqaProfile(
            lead_id="lead_no_preview_signals",
            company_name="Trust Atelier",
            state="GUARDAR",
            score=0,
            angle="premium_visual_and_trust",
            recommended_channel="email",
            evidence=(
                _evidence("ev_050", 0.9),
                _evidence("ev_051", 0.9),
            ),
            preview_recommended=False,
            premium_visual_fit=1.0,
            expansion_signal=0.0,
            web_mismatch_signal=0.0,
            multi_service_signal=0.0,
            trust_signal=1.0,
            conversion_signal=1.0,
            access_signal=1.0,
            evidence_quality=0.9,
            outreach_angle="premium_visual_and_trust",
        )

        scored = score_profile(profile)

        self.assertFalse(scored.preview_recommended)
        self.assertEqual(scored.state, "DESCARTAR")


if __name__ == "__main__":
    unittest.main()
