from __future__ import annotations

import unittest

from BANQA_METHOD_V6.banqa_method.messaging import generate_email, generate_whatsapp
from BANQA_METHOD_V6.banqa_method.messaging_ai import pulir
from BANQA_METHOD_V6.banqa_method.models import BanqaProfile, MessageDraft
from BANQA_METHOD_V6.tests.fixtures import profile_payload


def _profile() -> BanqaProfile:
    return BanqaProfile.from_dict(profile_payload())


def _evidence_claims(draft: MessageDraft, profile: BanqaProfile) -> tuple[str, ...]:
    by_id = {item.evidence_id: item for item in profile.evidence}
    return tuple(by_id[eid].safe_claim for eid in draft.evidence_ids)


class MessagingAiTests(unittest.TestCase):
    def test_polish_rewrites_body_when_engine_returns_valid_text(self) -> None:
        profile = _profile()
        draft = generate_email(profile, language="es")
        claims = _evidence_claims(draft, profile)

        def engine(system: str, user: str) -> str:
            # A more human rewrite that keeps every claim and the soft close.
            return (
                "Hola, eché un vistazo a Atelier Nova y me quedé con un detalle muy concreto: "
                f"{claims[0]} {claims[1]} Creo que ahí hay una oportunidad real para que la web "
                "acompañe mejor a vuestra marca. Soy Alex, de AstroNexo Studio. "
                "Si te encaja, te enseño una dirección inicial; y si no es el momento, no pasa nada."
            )

        polished = pulir(draft, profile, "es", engine=engine)

        self.assertIsInstance(polished, MessageDraft)
        self.assertNotEqual(polished.body, draft.body)
        # Metadata is preserved; only the body changed.
        self.assertEqual(polished.channel, draft.channel)
        self.assertEqual(polished.subject, draft.subject)
        self.assertEqual(polished.evidence_ids, draft.evidence_ids)
        self.assertEqual(polished.preview, draft.preview)
        self.assertEqual(polished.language, draft.language)
        # Every claim survived and so did the soft close.
        for claim in claims:
            self.assertIn(claim, polished.body)
        self.assertIn("no pasa nada", polished.body.lower())

    def test_polish_returns_original_when_engine_is_none(self) -> None:
        profile = _profile()
        draft = generate_email(profile)

        result = pulir(draft, profile, "es", engine=lambda system, user: None)

        self.assertEqual(result.body, draft.body)
        self.assertEqual(result, draft)

    def test_polish_returns_original_when_engine_raises(self) -> None:
        profile = _profile()
        draft = generate_whatsapp(profile)

        def boom(system: str, user: str) -> str:
            raise RuntimeError("groq exploded")

        result = pulir(draft, profile, "es", engine=boom)

        self.assertEqual(result.body, draft.body)

    def test_polish_rejects_output_that_drops_evidence(self) -> None:
        profile = _profile()
        draft = generate_email(profile)

        def engine(system: str, user: str) -> str:
            # Natural sounding but the evidence claim is gone -> must be rejected.
            return (
                "Hola, vi vuestra presencia online y me pareció muy cuidada. "
                "Creo que la web podría convertir mejor. Si te encaja te enseño algo; "
                "y si no es el momento, no pasa nada."
            )

        result = pulir(draft, profile, "es", engine=engine)

        self.assertEqual(result.body, draft.body)

    def test_polish_rejects_output_that_drops_soft_close(self) -> None:
        profile = _profile()
        draft = generate_email(profile)
        claims = _evidence_claims(draft, profile)

        def engine(system: str, user: str) -> str:
            return (
                f"Hola, miré Atelier Nova: {claims[0]} {claims[1]} "
                "Creo que hay una oportunidad clara. ¿Te enseño una idea? Llámame ya."
            )

        result = pulir(draft, profile, "es", engine=engine)

        self.assertEqual(result.body, draft.body)

    def test_polish_rejects_output_with_price_or_placeholder(self) -> None:
        profile = _profile()
        draft = generate_email(profile)
        claims = _evidence_claims(draft, profile)

        def engine_price(system: str, user: str) -> str:
            return (
                f"Hola [name], vi Atelier Nova: {claims[0]} {claims[1]} "
                "Te lo dejo en 290€. Si no es el momento, no pasa nada."
            )

        result = pulir(draft, profile, "es", engine=engine_price)

        self.assertEqual(result.body, draft.body)

    def test_polish_supports_english(self) -> None:
        profile = _profile()
        draft = generate_email(profile, language="en")
        claims = _evidence_claims(draft, profile)

        def engine(system: str, user: str) -> str:
            return (
                "Hi, I had a quick look at Atelier Nova and one thing stood out: "
                f"{claims[0]} {claims[1]} I genuinely think the site could carry that better. "
                "I'm Alex, from AstroNexo Studio. If it's a fit I'll show you a direction; "
                "and if it's not the right time, no worries."
            )

        polished = pulir(draft, profile, "en", engine=engine)

        self.assertNotEqual(polished.body, draft.body)
        for claim in claims:
            self.assertIn(claim, polished.body)
        self.assertIn("no worries", polished.body.lower())

    def test_default_engine_path_never_calls_groq_and_falls_back(self) -> None:
        # Exercises the REAL default-engine wiring (importing cerebro_ia and
        # building the engine) WITHOUT ever hitting Groq: we stub the brain's
        # low-level _generar so no network call can happen. The wrapper must
        # tolerate the stubbed engine and fall back to the deterministic draft.
        import importlib

        from BANQA_METHOD_V6.banqa_method import messaging_ai

        engine = messaging_ai._default_engine()
        if engine is None:
            self.skipTest("cerebro_ia not importable in this environment")

        import cerebro_ia  # type: ignore  # already on sys.path after _default_engine

        original_generar = cerebro_ia._generar
        cerebro_ia._generar = lambda system, user, *a, **k: (None, None)
        try:
            # Rebuild engine so it closes over the stubbed _generar.
            stubbed_engine = messaging_ai._default_engine()
            self.assertIsNotNone(stubbed_engine)
            profile = _profile()
            draft = generate_email(profile)

            result = pulir(draft, profile, "es", engine=stubbed_engine)

            self.assertIsInstance(result, MessageDraft)
            self.assertEqual(result.body, draft.body)  # safe fallback
            self.assertEqual(result.evidence_ids, draft.evidence_ids)
        finally:
            cerebro_ia._generar = original_generar
            importlib.invalidate_caches()

    def test_polish_rejects_unknown_language(self) -> None:
        profile = _profile()
        draft = generate_email(profile)

        result = pulir(draft, profile, "fr", engine=lambda system, user: "whatever")

        self.assertEqual(result.body, draft.body)


if __name__ == "__main__":
    unittest.main()
