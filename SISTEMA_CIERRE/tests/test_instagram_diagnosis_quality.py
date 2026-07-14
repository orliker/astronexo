# -*- coding: utf-8 -*-

from commercial_diagnosis import diagnose_commercial_need


def test_restaurant_profile_without_verified_web_absence_is_question_only():
    diagnosis = diagnose_commercial_need(
        {
            "nicho": "restaurante",
            "web_status": "unknown",
            "instagram": "restaurante_sol",
            "evidence": ["instagram_activo"],
        }
    )

    assert diagnosis.service_key == "captacion_local"
    assert diagnosis.confidence < 0.70
    assert diagnosis.claim_mode == "question"


def test_restaurant_with_verified_no_web_can_use_stronger_diagnosis():
    diagnosis = diagnose_commercial_need(
        {
            "nicho": "restaurante",
            "web_status": "none",
            "instagram": "restaurante_sol",
            "evidence": ["instagram_activo", "sin_web_oficial", "ficha_local_activa"],
        }
    )

    assert diagnosis.service_key == "captacion_local"
    assert diagnosis.confidence >= 0.70
    assert diagnosis.claim_mode == "assertive"


def test_verified_web_friction_beats_niche_only_social_assumption():
    diagnosis = diagnose_commercial_need(
        {
            "nicho": "hotel_alojamiento",
            "web_status": "needs_refresh",
            "instagram": "alto_canto",
            "evidence": ["instagram_activo", "slow:True", "web_mejorable"],
        }
    )
    assert diagnosis.service_key == "web_conversion"


def test_verified_web_friction_beats_b2b_niche_without_prospecting_evidence():
    diagnosis = diagnose_commercial_need(
        {
            "nicho": "startup_tecnologica",
            "web_status": "needs_refresh",
            "evidence": ["slow:True", "web_mejorable"],
        }
    )
    assert diagnosis.service_key == "web_conversion"
