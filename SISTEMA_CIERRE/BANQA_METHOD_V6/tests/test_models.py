import unittest

from BANQA_METHOD_V6.banqa_method.models import (
    BanqaProfile,
    Evidence,
    MessageDraft,
    ShadowResult,
)
from BANQA_METHOD_V6.tests.fixtures import (
    evidence_payload,
    invalid_draft_channel_payload,
    invalid_evidence_confidence_payload,
    invalid_profile_state_payload,
    profile_payload,
    shadow_result_payload,
)


class ModelContractTests(unittest.TestCase):
    def test_evidence_round_trip_preserves_the_contract(self) -> None:
        evidence = Evidence.from_dict(evidence_payload())
        self.assertEqual(evidence.to_dict(), evidence_payload())
        self.assertGreaterEqual(evidence.confidence, 0.0)
        self.assertLessEqual(evidence.confidence, 1.0)

    def test_profile_round_trip_preserves_canonical_state(self) -> None:
        profile = BanqaProfile.from_dict(profile_payload())
        self.assertEqual(profile.state, "ENVIAR_HOY")
        self.assertEqual(profile.to_dict(), profile_payload())

    def test_profile_round_trip_preserves_canonical_critical_blocks(self) -> None:
        payload = profile_payload()
        payload["critical_blocks"] = ["explicit_do_not_contact", "legal_risk"]

        profile = BanqaProfile.from_dict(payload)

        self.assertEqual(profile.critical_blocks, ("explicit_do_not_contact", "legal_risk"))
        self.assertEqual(profile.to_dict(), payload)

    def test_shadow_result_round_trip_preserves_nested_models(self) -> None:
        result = ShadowResult.from_dict(shadow_result_payload())
        self.assertEqual(result.to_dict(), shadow_result_payload())
        self.assertIsInstance(result.profile, BanqaProfile)
        self.assertIsInstance(result.profile.evidence[0], Evidence)
        self.assertIsInstance(result.drafts[0], MessageDraft)

    def test_rejects_non_canonical_profile_state(self) -> None:
        with self.assertRaises(ValueError):
            BanqaProfile.from_dict(invalid_profile_state_payload())

    def test_rejects_out_of_range_evidence_confidence(self) -> None:
        with self.assertRaises(ValueError):
            Evidence.from_dict(invalid_evidence_confidence_payload())

    def test_rejects_unknown_message_channel(self) -> None:
        with self.assertRaises(ValueError):
            MessageDraft.from_dict(invalid_draft_channel_payload())


if __name__ == "__main__":
    unittest.main()
