# -*- coding: utf-8 -*-
"""Commercial scoring separated from ticket size and channel eligibility."""

from __future__ import annotations

import re


ABILITY_BY_NICHE = {
    # Perfil BANQA (premium visual / multi-servicio): ticket alto.
    "interiorismo_decoracion": 23,
    "arquitectura": 23,
    "mueble_cocina": 20,
    "joyeria": 21,
    "fotografia_pro": 16,
    "startup_tecnologica": 24,
    "empresa_software": 23,
    "agencia_marketing": 22,
    "consultora_negocio": 21,
    "inmobiliaria_premium": 23,
    "hotel_alojamiento": 22,
    "clinica_medica": 22,
    "despacho_legal": 21,
    "veterinaria": 18,
    "gimnasio_academia": 16,
    "taller_mecanico": 15,
    "ecommerce_tienda": 20,
    "restaurante": 12,
    "barberia_peluqueria": 9,
    "estetica_belleza": 11,
    "tatuaje": 8,
    "optica": 14,
    "autoescuela": 14,
    "funeraria": 17,
}

NEED_BY_WEB_STATUS = {
    "none": 25,
    "broken": 24,
    "needs_refresh": 18,
    "unknown": 8,
    "good": 4,
    "excellent": 0,
}

MEDIUM_HIGH_NICHES = {
    key for key, value in ABILITY_BY_NICHE.items() if value >= 14
}

# Bloqueos "blandos": significan SOLO que no pudimos confirmar una web oficial suya,
# NO que tengan una. 'web_identidad_contradictoria' se asigna cuando encontramos una
# página cuyo título NO coincide con el negocio (web_url_verified queda vacío) -> es
# señal de que esa web no es suya, o sea que probablemente NO tienen web propia. El
# mensaje 'unknown' que reciben NO afirma "no tienes web", así que es seguro tratarlos
# como oportunidad. OJO: 'identidad_contradictoria' (sin 'web_', de lead_guard) es un
# conflicto real de identidad y SIGUE bloqueando: no se incluye aquí.
SOFT_WEB_BLOCKS = {"web_no_confirmada", "web_identidad_contradictoria"}


def score_lead(lead: dict) -> dict:
    result = dict(lead)
    reasons: list[str] = []
    niche = str(result.get("nicho") or result.get("sector") or "").lower()

    ability = ABILITY_BY_NICHE.get(niche, 10)
    if result.get("multiple_locations"):
        ability += 3
        reasons.append("varias_ubicaciones")
    if result.get("premium_positioning"):
        ability += 2
        reasons.append("posicionamiento_premium")
    ability = min(25, ability)

    web_status = result.get("web_status") or _legacy_web_status(result)
    need = NEED_BY_WEB_STATUS.get(web_status, 8)
    if result.get("missing_booking"):
        need += 3
        reasons.append("sin_reservas_directas")
    if result.get("missing_menu_qr") and niche == "restaurante":
        need += 2
        reasons.append("sin_menu_qr")
    if result.get("automation_fit"):
        need += 3
        reasons.append("automatizacion_relevante")
    need = min(25, need)
    reasons.append(f"web:{web_status}")

    timing = 0
    growth_signals = list(result.get("growth_signals") or [])
    if growth_signals:
        timing += min(12, len(growth_signals) * 7)
        reasons.extend(f"crecimiento:{signal}" for signal in growth_signals[:3])
    review_count = _int(result.get("review_count"))
    if review_count >= 300:
        timing += 7
        reasons.append("demanda_alta")
    elif review_count >= 100:
        timing += 6
        reasons.append("demanda_probada")
    elif review_count >= 30:
        timing += 3
    if result.get("recent_activity"):
        timing += 5
        reasons.append("actividad_reciente")
    if result.get("tiene_social") or result.get("instagram"):
        timing += 4
        reasons.append("presencia_social_activa")
    timing = min(25, timing)

    confidence = float(result.get("contact_confidence", 0) or 0)
    if result.get("owner_contact"):
        decision_maker = 25
        reasons.append("contacto_propietario")
    elif result.get("decision_maker_name"):
        decision_maker = 20
        reasons.append("decisor_identificado")
    elif result.get("contact_source") in {"official_instagram", "official_site"}:
        decision_maker = 15
        reasons.append("contacto_oficial_directo")
    elif confidence >= 0.75:
        decision_maker = 10
    elif confidence >= 0.65:
        decision_maker = 7
    else:
        decision_maker = 2

    probability = min(100, ability + need + timing + decision_maker)
    ticket = "alto" if ability >= 21 else "medio" if ability >= 14 else "bajo"
    commercial = _commercial_priority(
        result,
        niche=niche,
        web_status=web_status,
        capacity=ability,
    )

    result.update(
        {
            "ability_score": ability,
            "need_score": need,
            "timing_score": timing,
            "decision_maker_score": decision_maker,
            "probability_score": probability,
            **commercial,
            "ticket": ticket,
            "recommended_offer": recommended_offer(result, niche, web_status),
            "score_reasons": reasons,
            "web_status": web_status,
        }
    )
    return result


def _commercial_priority(
    lead: dict,
    *,
    niche: str,
    web_status: str,
    capacity: int,
) -> dict:
    """Rank likely buyers, not merely businesses from expensive niches."""
    reasons: list[str] = []

    intent = 0
    growth_signals = list(lead.get("growth_signals") or [])
    if growth_signals:
        intent += min(16, len(growth_signals) * 8)
        reasons.extend(f"intencion:{item}" for item in growth_signals[:3])
    reviews = _int(lead.get("review_count"))
    if reviews >= 300:
        intent += 7
    elif reviews >= 100:
        intent += 5
    elif reviews >= 30:
        intent += 2
    if lead.get("recent_activity"):
        intent += 5
    if lead.get("tiene_social") or lead.get("instagram"):
        intent += 2
    intent = min(30, intent)

    pain = {
        "none": 20,
        "broken": 19,
        "needs_refresh": 14,
        "unknown": 5,
        "good": 3,
        "excellent": 0,
    }.get(web_status, 5)
    if lead.get("missing_booking"):
        pain += 3
    if niche == "restaurante" and lead.get("missing_menu_qr"):
        pain += 2
    if lead.get("automation_fit"):
        pain += 3
    pain = min(20, pain)

    confidence = float(lead.get("contact_confidence", 0) or 0)
    if lead.get("owner_contact"):
        access = 15
    elif lead.get("decision_maker_name"):
        access = 12
    elif lead.get("contact_source") in {"official_instagram", "official_site"}:
        access = 10
    elif confidence >= 0.75:
        access = 7
    elif confidence >= 0.65:
        access = 5
    else:
        access = 1

    evidence_items = list(lead.get("evidence") or [])
    web_confidence = float(lead.get("web_confidence", 0) or 0)
    evidence = min(6, round(web_confidence * 6))
    evidence += min(2, len(evidence_items))
    if lead.get("contact_source") in {
        "official_instagram",
        "official_site",
        "google_business",
    }:
        evidence += 2
    evidence = min(10, evidence)

    penalty = 0
    if web_status == "unknown" and web_confidence < 0.5:
        penalty += 4
        reasons.append("penalizacion:evidencia_web_insuficiente")
    if not evidence_items and not lead.get("contact_source"):
        penalty += 2
    if set(lead.get("blocks") or []) - SOFT_WEB_BLOCKS:
        penalty += 25

    total = max(0, min(100, intent + capacity + pain + access + evidence - penalty))
    return {
        "intent_score": intent,
        "capacity_score": capacity,
        "pain_score": pain,
        "access_score": access,
        "evidence_score": evidence,
        "priority_penalty": penalty,
        "commercial_priority_score": total,
        "commercial_reasons": reasons,
    }


def recommended_offer(lead: dict, niche: str | None = None, web_status: str | None = None) -> str:
    niche = niche or str(lead.get("nicho") or "").lower()
    web_status = web_status or str(lead.get("web_status") or "unknown")
    if lead.get("automation_fit"):
        return "automatizacion_whatsapp"
    if niche == "restaurante" and (lead.get("missing_menu_qr") or web_status == "none"):
        return "menu_qr_web"
    if web_status in {"broken", "needs_refresh"}:
        return "renovacion_web"
    if web_status == "none":
        return "web_nueva"
    if niche in {"hotel_alojamiento", "clinica_medica", "gimnasio_academia"}:
        return "reservas_y_conversion"
    return "auditoria_digital"


def eligible_for_whatsapp(lead: dict) -> bool:
    phone = re.sub(r"\D", "", str(lead.get("telefono") or ""))
    score = int(lead.get("probability_score", 0) or 0)
    web_status = str(lead.get("web_status") or "unknown")
    blocking = set(lead.get("blocks") or []) - SOFT_WEB_BLOCKS
    evidence = set(lead.get("evidence") or [])
    public_listing_claimed = "ficha_publica_verificada" in evidence
    verified_weekend_listing = public_listing_claimed and (
        (
            lead.get("opens_saturday") is True
            and "horario_sabado_publicado" in evidence
        )
        or (
            lead.get("opens_sunday") is True
            and "horario_domingo_publicado" in evidence
        )
    )
    clear_verified_need = (
        web_status in {"none", "broken"}
        and float(lead.get("web_confidence", 0) or 0) >= 0.8
        and score >= 47
    )
    verified_refresh_need = (
        web_status == "needs_refresh"
        and float(lead.get("web_confidence", 0) or 0) >= 0.8
        and score >= 44
    )
    verified_booking_gap = (
        bool(lead.get("missing_booking"))
        and float(lead.get("web_confidence", 0) or 0) >= 0.8
        and score >= 35
    )
    safe_unknown_opportunity = (
        web_status == "unknown"
        and not public_listing_claimed
        and set(lead.get("blocks") or []) <= SOFT_WEB_BLOCKS
        and (
            (lead.get("ticket") in {"medio", "alto"} and score >= 34)
            or (
                # Ticket bajo = pequeño negocio sin web (el pool natural de WhatsApp;
                # los premium suelen tener web y van por email). No exigimos 'social'
                # porque el scraper casi nunca lo captura y dejaba el canal en 0.
                lead.get("ticket") == "bajo"
                and score >= 30
            )
        )
    )
    verified_weekend_opportunity = (
        verified_weekend_listing
        and score >= 25
        and int(lead.get("lead_quality_score", 0) or 0) >= 65
    )
    return bool(
        not blocking
        and lead.get("country") in {"ES", "PT"}
        and is_mobile_es_pt(phone)
        and float(lead.get("contact_confidence", 0) or 0) >= 0.65
        and (
            score >= 55
            or clear_verified_need
            or verified_refresh_need
            or verified_booking_gap
            or verified_weekend_opportunity
            or safe_unknown_opportunity
        )
    )


def eligible_for_email(lead: dict) -> bool:
    email = str(lead.get("email") or "").strip().lower()
    return bool(
        not lead.get("blocks")
        and lead.get("ticket") in {"medio", "alto"}
        and int(lead.get("probability_score", 0) or 0) >= 65
        and float(lead.get("contact_confidence", 0) or 0) >= 0.8
        and _valid_email(email)
    )


def _legacy_web_status(lead: dict) -> str:
    state = str(lead.get("web_estado") or "").lower()
    if state in {"sin_web", "no_web"} or lead.get("tiene_web") is False:
        return "none"
    if state in {"caida", "error"}:
        return "broken"
    if state == "mejorable" or lead.get("web_lento") or lead.get("web_mobile") is False:
        return "needs_refresh"
    if state == "ok" or lead.get("tiene_web") is True:
        return "good"
    return "unknown"


def is_mobile_es_pt(phone: str) -> bool:
    if phone.startswith("34") and len(phone) == 11:
        return phone[2] in "67"
    if phone.startswith("351") and len(phone) == 12:
        return phone[3] == "9"
    return False


_mobile_es_pt = is_mobile_es_pt


def _valid_email(email: str) -> bool:
    return bool(re.fullmatch(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", email, re.I))


def _int(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0
