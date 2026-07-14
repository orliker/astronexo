# -*- coding: utf-8 -*-

from instagram_research import build_evidence, build_instagram_dm, derive_lead_clue


def test_build_evidence_keeps_observed_profile_signals():
    result = build_evidence(
        {
            "u": "studio_luz",
            "meta": 'Studio Luz (@studio_luz): "Estética em Lisboa | Marcações por DM"',
            "header": "Studio Luz | Estética | Lisboa | Marcações por DM",
            "hasExternalLink": False,
        }
    )

    assert "instagram_activo" in result["observed_evidence"]
    assert "reserva_por_dm" in result["observed_evidence"]
    assert result["profile_clue"] == "Estética em Lisboa"
    assert "sin_web_oficial" not in result["observed_evidence"]


def test_build_evidence_marks_visible_booking_and_link_without_inventing_friction():
    result = build_evidence(
        {
            "u": "clinica_sol",
            "meta": 'Clínica Sol (@clinica_sol): "Dentista | Agende online"',
            "header": "Clínica Sol | Dentista | Agende online | clinicadental.pt",
            "hasExternalLink": True,
        }
    )

    assert "web_link_visible" in result["observed_evidence"]
    assert "reserva_online_visible" in result["observed_evidence"]
    assert "sin_reserva_online_visible" not in result["observed_evidence"]


def test_profile_clue_ignores_sponsored_metadata_noise():
    result = build_evidence(
        {
            "u": "studio_real",
            "meta": 'Sponsored: "Sponsored:"',
            "header": "studio_real | Studio Real | Tattoo & Piercing Coimbra",
            "hasExternalLink": True,
        }
    )
    assert result["profile_clue"] != "Sponsored:"
    assert "Tattoo" in result["profile_clue"] or "Studio Real" in result["profile_clue"]


def test_dm_uses_profile_clue_and_question_when_confidence_is_low():
    lead = {
        "nombre": "Studio Luz",
        "idioma": "portugues",
        "profile_clue": "Estética em Lisboa",
    }
    diagnosis = {
        "service_label": "automação de WhatsApp e Instagram",
        "pain_point": "poderia haver uma oportunidade de organizar melhor as marcações",
        "expected_outcome": "responder e agendar sem depender de cada mensagem manual",
        "confidence": 0.62,
        "claim_mode": "question",
    }

    message = build_instagram_dm(lead, diagnosis)

    assert "Estética em Lisboa" in message
    assert "poderia haver" in message
    assert "automação de WhatsApp e Instagram" in message
    assert "garant" not in message.lower()


def test_derive_lead_clue_prefers_verified_conversion_friction():
    clue = derive_lead_clue(
        {
            "nombre": "O Palco",
            "nicho": "restaurante",
            "idioma": "Portugues",
            "ciudad": "Coimbra",
            "web_status": "needs_refresh",
            "evidence": ["web_oficial:https://o-palco.pt", "slow:True", "mobile:True"],
        }
    )
    assert "site oficial" in clue["text"]
    assert "carregamento" in clue["text"]
    assert clue["source"] == "auditoria_web"


def test_derive_lead_clue_uses_human_niche_labels():
    clue = derive_lead_clue(
        {
            "nicho": "barberia_peluqueria",
            "idioma": "Portugues",
            "ciudad": "Coimbra",
            "evidence": ["instagram_activo"],
        }
    )
    assert "barbearia" in clue["text"]
    assert "barberia peluqueria" not in clue["text"]


def test_spanish_dm_uses_an_honest_question_not_an_assertive_pain_claim():
    message = build_instagram_dm(
        {
            "nombre": "Veganashi",
            "idioma": "Espanol",
            "profile_clue": "la web oficial presenta una carga más lenta",
            "clue_source": "auditoria_web",
        },
        {
            "diagnosis_service_key": "web_conversion",
            "service_label": "landing o web de conversión",
            "pain_point": "la web ya existe, pero hoy deja demasiado espacio entre la visita y la consulta",
            "expected_outcome": "convertir visitas en solicitudes",
            "claim_mode": "assertive",
        },
    )
    assert "¿podría haber margen" in message.lower()
    assert "una pregunta" in message.lower()
