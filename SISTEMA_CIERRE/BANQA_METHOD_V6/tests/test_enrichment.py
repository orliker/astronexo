from __future__ import annotations

from copy import deepcopy
import unittest

from BANQA_METHOD_V6.banqa_method.enrichment import enrich_lead
from BANQA_METHOD_V6.banqa_method.models import BanqaProfile


class EnrichmentTests(unittest.TestCase):
    def test_suggested_channel_requires_an_available_channel(self) -> None:
        email_profile = enrich_lead(
            {
                "lead_id": "email_lead",
                "company_name": "Email Studio",
                "email": "contacto@ejemplo.com",
            }
        )
        instagram_profile = enrich_lead(
            {
                "lead_id": "instagram_lead",
                "company_name": "Instagram Studio",
                "instagram_url": "https://example.com/instagram-studio",
            }
        )
        no_channel_profile = enrich_lead(
            {"lead_id": "no_channel", "company_name": "No Channel Studio"}
        )

        self.assertEqual(email_profile.suggested_channel, "email")
        self.assertEqual(instagram_profile.suggested_channel, "instagram")
        self.assertEqual(no_channel_profile.suggested_channel, "email")

    def test_enrich_lead_builds_conservative_evidence_signals_and_outreach_brief(self) -> None:
        lead = {
            "lead_id": "lead_shadow_001",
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
            "contact_name": "Luna Costa",
            "contact_email": "luna@studioaurora.test",
            "inferred_need": "They probably need a full rebrand before the opening.",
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
        original = deepcopy(lead)

        profile = enrich_lead(lead)

        self.assertEqual(lead, original)
        self.assertIsInstance(profile, BanqaProfile)
        self.assertEqual(profile.lead_id, "lead_shadow_001")
        self.assertEqual(profile.company_name, "Studio Aurora")
        self.assertEqual(profile.state, "GUARDAR")
        self.assertEqual(profile.score, 0)
        self.assertEqual(profile.suggested_channel, "email")
        self.assertEqual(profile.recommended_channel, "email")
        self.assertEqual(profile.first_message_type, "audit_teaser")
        self.assertEqual(profile.recommended_offer, "renovacion_web")
        self.assertEqual(profile.outreach_angle, "premium_visual_and_web_gap")
        self.assertEqual(profile.followup_strategy, "share_brief_audit_then_soft_followup")
        self.assertIn("new Lisbon studio", profile.reason_for_contact)
        self.assertIn("portfolio journey", profile.personalization_evidence)
        self.assertGreaterEqual(profile.premium_visual_fit, 0.8)
        self.assertGreaterEqual(profile.expansion_signal, 0.8)
        self.assertGreaterEqual(profile.web_mismatch_signal, 0.8)
        self.assertEqual(profile.multi_service_signal, 1.0)
        self.assertGreaterEqual(profile.trust_signal, 0.6)
        self.assertGreaterEqual(profile.conversion_signal, 0.7)
        self.assertGreaterEqual(profile.access_signal, 0.7)
        self.assertGreaterEqual(profile.evidence_quality, 0.8)

        safe_claims = {item.safe_claim for item in profile.evidence}
        self.assertIn(
            "The official site highlights editorial photography and art direction.",
            safe_claims,
        )
        self.assertIn(
            "The services page lists branding, web design and editorial production.",
            safe_claims,
        )
        self.assertIn(
            "The lead explicitly mentions a new Lisbon studio opening in September.",
            safe_claims,
        )
        self.assertNotIn(
            "They probably need a full rebrand before the opening.",
            safe_claims,
        )
        self.assertNotIn("They probably need a full rebrand before the opening.", profile.notes or "")

        serialized = profile.to_dict()
        self.assertEqual(serialized["reason_for_contact"], profile.reason_for_contact)
        self.assertEqual(serialized["personalization_evidence"], profile.personalization_evidence)
        self.assertEqual(serialized["recommended_offer"], "renovacion_web")

    def test_enrich_lead_preserves_packet_observed_at_over_lead_observed_at(self) -> None:
        lead = {
            "lead_id": "lead_shadow_003",
            "company_name": "Atelier Nova",
            "observed_at": "2026-06-19T09:00:00+01:00",
            "evidence_packets": [
                {
                    "kind": "official_web",
                    "text": "The site highlights a premium editorial portfolio.",
                    "safe_claim": "The site highlights a premium editorial portfolio.",
                    "source_url": "https://example.test/atelier-nova",
                    "confidence": 0.9,
                    "observed_at": "2026-06-19T09:45:00+01:00",
                    "signals": ["premium_visual_fit"],
                }
            ],
        }

        profile = enrich_lead(lead)

        self.assertEqual(len(profile.evidence), 1)
        self.assertEqual(
            profile.evidence[0].observed_at,
            "2026-06-19T09:45:00+01:00",
        )

    def test_enrich_lead_leaves_copy_fields_empty_without_explicit_evidence(self) -> None:
        lead = {
            "lead_id": "lead_shadow_004",
            "company_name": "Minimal House",
            "observed_at": "2026-06-19T11:00:00+01:00",
            "services": ["branding", "web design"],
        }

        profile = enrich_lead(lead)

        self.assertEqual(profile.reason_for_contact, None)
        self.assertEqual(profile.personalization_evidence, None)

    def test_enrich_lead_uses_shadow_reference_with_lower_confidence_when_url_is_missing(self) -> None:
        lead = {
            "lead_id": "lead_shadow_002",
            "company_name": "Casa Delta",
            "observed_at": "2026-06-19T10:20:00+01:00",
            "services": ["interior styling", "home staging"],
            "evidence_packets": [
                {
                    "kind": "explicit_note",
                    "text": "The lead explicitly says they are launching staging packages for developers.",
                    "safe_claim": "The lead explicitly says they are launching staging packages for developers.",
                    "confidence": 0.88,
                    "observed_at": "2026-06-19T10:20:00+01:00",
                    "signals": ["expansion_signal", "multi_service_signal"],
                }
            ],
        }

        profile = enrich_lead(lead)

        self.assertEqual(len(profile.evidence), 1)
        evidence = profile.evidence[0]
        self.assertEqual(evidence.source_url, "shadow://lead_shadow_002/evidence/1")
        self.assertLess(evidence.confidence, 0.88)
        self.assertLess(profile.evidence_quality, 0.88)

    def test_enrich_lead_transports_only_explicit_canonical_critical_blocks(self) -> None:
        lead = {
            "lead_id": "lead_shadow_005",
            "company_name": "North Signal",
            "observed_at": "2026-06-19T12:30:00+01:00",
            "critical_blocks": [
                " explicit_do_not_contact ",
                "legal_risk",
                "not_a_real_block",
                "",
            ],
        }

        profile = enrich_lead(lead)

        self.assertEqual(profile.critical_blocks, ("explicit_do_not_contact", "legal_risk"))
        self.assertEqual(
            profile.to_dict()["critical_blocks"],
            ["explicit_do_not_contact", "legal_risk"],
        )


if __name__ == "__main__":
    unittest.main()
