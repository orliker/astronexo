# -*- coding: utf-8 -*-

from unittest.mock import patch

import ai_team
import fallback_copy
import message_guard
import message_strategy
from enviar_email_directo import _firmar


LEADS = (
    {
        "nombre": "Cantina Machito",
        "idioma": "Espanol",
        "nicho": "restaurante",
        "web_status": "good",
        "profile_clue": "No hacemos reservas",
        "evidence": ["instagram_activo"],
    },
    {
        "nombre": "Casa Lima",
        "idioma": "Portugues",
        "nicho": "restaurante",
        "web_status": "good",
        "evidence": ["sin_carta_online"],
    },
    {
        "nombre": "North Studio",
        "idioma": "English",
        "nicho": "ecommerce_tienda",
        "web_status": "good",
        "evidence": ["catalogo_sin_checkout"],
    },
)


def test_fallback_only_classifies_quota_errors():
    assert fallback_copy.is_quota_exhaustion("daily_limit_reached")
    assert fallback_copy.is_quota_exhaustion("http_429: RESOURCE_EXHAUSTED")
    assert not fallback_copy.is_quota_exhaustion("missing_api_key")
    assert not fallback_copy.is_quota_exhaustion("connection reset")


@patch("message_strategy.ai_team.gemini_generate")
def test_quota_exhaustion_uses_valid_fallback_in_every_channel(generate):
    generate.return_value = ai_team.AIResult(
        False, provider="gemini", model="test", error="daily_limit_reached"
    )
    for lead in LEADS:
        for channel in ("whatsapp", "instagram", "email"):
            result = message_strategy.generate_with_gemini(lead, channel)
            assert result["ok"] is True
            assert result["engine"] == "fallback:composed-v1"
            if channel == "email":
                assert not message_strategy.validate_email_copy(
                    result["subject"], result["body"], lead
                )
            else:
                errors = message_guard.validate_message(result["text"], lead)
                if channel == "instagram":
                    errors = [
                        error for error in errors
                        if error not in {"demasiado_largo", "demasiadas_lineas"}
                    ]
                assert not errors


@patch("message_strategy.ai_team.gemini_generate")
def test_non_quota_failure_does_not_use_fallback(generate):
    generate.return_value = ai_team.AIResult(
        False, provider="gemini", model="test", error="missing_api_key"
    )
    result = message_strategy.generate_with_gemini(LEADS[0], "whatsapp")
    assert result["ok"] is False
    assert result["error"] == "missing_api_key"


@patch("message_strategy.ai_team.gemini_generate")
def test_rejected_generic_gemini_copy_uses_safe_fallback(generate):
    generate.return_value = ai_team.AIResult(
        True,
        text=(
            "Hola, soy Alex de AstroNexo Studio. Tenéis mucho movimiento en Instagram "
            "y se os escapan clientes. Hemos preparado una demo. ¿Te la enseño?"
        ),
        provider="gemini",
        model="test",
    )
    result = message_strategy.generate_with_gemini(
        {**LEADS[0], "profile_clue": "", "evidence": ["busqueda_web_completada_sin_coincidencia"]},
        "whatsapp",
    )
    assert result["ok"] is True
    assert result["engine"] == "fallback:composed-v1"
    assert "muletilla_generica" in result["fallback_trigger"]


def test_fallback_is_stable_but_varied_between_businesses():
    leads = [
        {**LEADS[0], "nombre": f"Restaurante {index}", "telefono": f"3460000{index:03d}"}
        for index in range(30)
    ]
    messages = [fallback_copy.generate(lead, "whatsapp")["text"] for lead in leads]
    assert len(set(messages)) >= 25
    assert fallback_copy.generate(leads[0], "whatsapp")["text"] == messages[0]


def test_walk_in_fallback_never_offers_reservations():
    result = fallback_copy.generate(LEADS[0], "whatsapp")
    assert not message_guard.validate_message(result["text"], LEADS[0])
    assert "reserva" not in result["text"].lower()


def test_english_signature_stays_in_english():
    body = _firmar("A complete English message.", "English")
    assert body.endswith("Best,\nAlex — AstroNexo Studio")
    assert "Un saludo" not in body


def test_fallback_engine_is_approved_for_senders():
    assert message_strategy.approved_engine("fallback:composed-v1")
    assert not message_strategy.approved_engine("legacy_template")
