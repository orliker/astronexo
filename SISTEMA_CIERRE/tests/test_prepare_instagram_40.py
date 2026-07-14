# -*- coding: utf-8 -*-

from unittest.mock import patch

from prepare_instagram_40 import build_campaign


def _lead(handle: str, name: str, score: int = 70) -> dict:
    return {
        "instagram": handle,
        "nombre": name,
        "nicho": "estetica_belleza",
        "idioma": "Portugues",
        "ciudad": "Coimbra",
        "web_status": "unknown",
        "evidence": ["instagram_activo", "sin_reserva_online_visible"],
        "commercial_priority_score": score,
    }


@patch("prepare_instagram_40.message_strategy.generate_with_gemini")
def test_build_campaign_deduplicates_sent_and_keeps_audit_fields(generate):
    generate.side_effect = lambda lead, channel: {
        "ok": True,
        "text": f"Olá, sou Alex da AstroNexo Studio. Vi um detalhe específico em {lead['nombre']}. Posso mostrar uma prévia gratuita pensada para este negócio?",
        "model": "test",
    }
    leads = [
        _lead("@studio_um", "Studio Um", 80),
        _lead("studio_um", "Duplicado", 60),
        _lead("studio_dois", "Studio Dois", 70),
        _lead("ja_enviado", "Já Enviado", 90),
    ]

    queue, report = build_campaign(leads, already_sent={"ja_enviado"}, cap=2)

    assert [item["username"] for item in queue] == ["studio_um", "studio_dois"]
    assert len(report["approved"]) == 2
    assert all(item["diagnosis"]["service_label"] for item in report["approved"])
    assert all(item["clue"]["source"] for item in report["approved"])
    assert len({item["message"] for item in queue}) == 2


@patch("prepare_instagram_40.message_strategy.generate_with_gemini")
def test_build_campaign_excludes_large_non_target_brand(generate):
    generate.side_effect = lambda lead, channel: {
        "ok": True,
        "text": f"Olá, sou Alex da AstroNexo Studio. Vi um detalhe específico em {lead['nombre']}. Posso mostrar uma prévia gratuita pensada para este negócio?",
        "model": "test",
    }
    queue, report = build_campaign(
        [_lead("wortenpt", "Worten", 99), _lead("studio_local", "Studio Local", 70)],
        already_sent=set(),
        cap=1,
    )
    assert [item["username"] for item in queue] == ["studio_local"]
    assert any(item["reason"] == "excluded_brand" for item in report["rejected"])


@patch("prepare_instagram_40.message_strategy.generate_with_gemini")
def test_build_campaign_has_hard_generation_budget(generate):
    generate.return_value = {"ok": False, "error": "quality_rejected"}
    leads = [_lead(f"studio_{index}", f"Studio {index}", 100 - index) for index in range(40)]

    queue, report = build_campaign(leads, already_sent=set(), cap=5)

    assert queue == []
    assert generate.call_count == 15
    assert report["generation_attempts"] == report["generation_budget"] == 15
