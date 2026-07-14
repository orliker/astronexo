# -*- coding: utf-8 -*-
"""Final closing-intent gate before outbound outreach.

This layer is stricter than scoring. A lead can look commercially interesting
and still be a bad send if identity, contact evidence, or pain is weak.
"""

from __future__ import annotations

import re

from lead_scoring import SOFT_WEB_BLOCKS, is_mobile_es_pt
from service_intelligence import diagnose_offer


# Grado C (closing_score 48-61) INCLUIDO: para el pool real (negocios sin web, media
# ~50) la mayoría de leads legítimos y sin bloqueos caen en C. Excluirlo dejaba el
# canal en ~1/día. C sigue exigiendo CERO bloqueos (closing_sendable), así que filtra
# lo realmente débil (grado D). Email mantiene su propio gate estricto aparte.
SENDABLE_GRADES = {"A+", "A", "B", "C"}
EXCLUDED_BRAND_TERMS = {
    "100 montaditos",
    "burger king",
    "carrefour",
    "decathlon",
    "decenio",
    "domino",
    "hilton",
    "ikea",
    "kfc",
    "leroy merlin",
    "lidl",
    "mango",
    "mcdonald",
    "media markt",
    "mediamarkt",
    "mercadona",
    "new balance",
    "nike",
    "pandora",
    "boutique dos relogios",
    "boutique dos relógios",
    "kopke",
    "cockburn's",
    "jysk",
    "espaco casa",
    "espaço casa",
    "oro vivo",
    "pluricosmetica",
    "pluricosmética",
    "aldo",
    "vilanova",
    "primark",
    "pull&bear",
    "pull bear",
    "starbucks",
    "sandro ferrone",
    "sunglass hut",
    "the north face",
    "worten",
    "wells otica",
    "wells ótica",
    "zara",
}


def assess_closing_intent(lead: dict) -> dict:
    result = dict(lead)
    plan = diagnose_offer(result)
    blocks = set(result.get("blocks") or [])
    hard_blocks = blocks - SOFT_WEB_BLOCKS
    reasons: list[str] = []
    closing_blocks: list[str] = []

    quality = _int(result.get("lead_quality_score"))
    priority = _int(result.get("commercial_priority_score"))
    probability = _int(result.get("probability_score"))
    contact_confidence = float(result.get("contact_confidence", 0) or 0)
    web_confidence = float(result.get("web_confidence", 0) or 0)
    evidence_count = len(list(result.get("evidence") or []))
    evidence = set(result.get("evidence") or [])
    verified_weekend_listing = "ficha_publica_verificada" in evidence and (
        (
            result.get("opens_saturday") is True
            and "horario_sabado_publicado" in evidence
        )
        or (
            result.get("opens_sunday") is True
            and "horario_domingo_publicado" in evidence
        )
    )
    web_status = str(result.get("web_status") or "unknown")
    phone = re.sub(r"\D", "", str(result.get("telefono") or result.get("telefono_visible") or ""))

    score = 0
    if quality >= 80:
        score += 24
        reasons.append("calidad_alta")
    elif quality >= 65:
        score += 18
        reasons.append("calidad_suficiente")
    elif quality >= 50:
        score += 10
        reasons.append("calidad_media")
    else:
        closing_blocks.append("calidad_insuficiente_para_cierre")

    if priority >= 80:
        score += 26
        reasons.append("prioridad_comercial_alta")
    elif priority >= 65:
        score += 20
        reasons.append("prioridad_comercial_suficiente")
    elif priority >= 52:
        score += 12
        reasons.append("prioridad_comercial_media")
    elif (
        priority >= 40
        and quality >= 80
        and web_status in {"none", "broken", "needs_refresh"}
        and web_confidence >= 0.8
    ):
        score += 12
        reasons.append("prioridad_media_con_dolor_verificado")
    elif (
        priority >= 32
        and quality >= 80
        and bool(result.get("missing_booking"))
        and web_confidence >= 0.8
    ):
        score += 18
        reasons.append("prioridad_media_con_reserva_ausente_verificada")
    elif (
        priority >= 18
        and quality >= 75
        and contact_confidence >= 0.72
        and web_status not in {"good", "excellent"}
    ):
        # La prioridad comercial está deprimida para webs 'unknown' (sin dolor web
        # verificable), pero un negocio de ALTA calidad, contacto fiable y SIN web
        # buena es un lead legítimo con necesidad real. Compensamos para que el canal
        # no quede en cero. (A los que SÍ tienen web buena no se les contacta aquí.)
        score += 22
        reasons.append("calidad_alta_compensa_prioridad")
    elif (
        priority >= 18
        and quality >= 65
        and contact_confidence >= 0.72
        and verified_weekend_listing
    ):
        score += 24
        reasons.append("oportunidad_local_fin_de_semana")
    else:
        closing_blocks.append("prioridad_comercial_debil")

    if probability >= 75:
        score += 12
    elif probability >= 60:
        score += 8
    elif probability >= 45:
        score += 4

    if contact_confidence >= 0.85:
        score += 14
        reasons.append("contacto_confiable")
    elif contact_confidence >= 0.72:
        score += 9
        reasons.append("contacto_usable")
    else:
        closing_blocks.append("contacto_poco_confiable")

    if evidence_count >= 2:
        score += 10
        reasons.append("evidencia_multiple")
    elif evidence_count == 1 or web_confidence >= 0.8:
        score += 7
        reasons.append("evidencia_presente")
    elif result.get("direccion") or result.get("lat") or result.get("lon") or result.get("id"):
        score += 5
        reasons.append("evidencia_local")
    else:
        closing_blocks.append("evidencia_insuficiente")

    if web_status in {"none", "broken", "needs_refresh"} and web_confidence >= 0.8:
        score += 8
        reasons.append("dolor_web_verificado")
    elif web_status in {"good", "excellent"}:
        score += 4
        reasons.append("web_activa_enfocar_conversion")
    elif web_status == "unknown":
        score -= 5
        reasons.append("web_desconocida")

    if verified_weekend_listing:
        score += 8
        reasons.append("horario_fin_de_semana_verificado")

    if result.get("owner_contact") or result.get("decision_maker_name"):
        score += 6
        reasons.append("acceso_decisor")
    if result.get("tiene_social") or result.get("instagram"):
        score += 4
        reasons.append("presencia_social")
    if _int(result.get("review_count")) >= 100:
        score += 4
        reasons.append("demanda_probada")
    if result.get("growth_signals"):
        score += 5
        reasons.append("senales_crecimiento")
    if result.get("missing_booking") and web_confidence >= 0.8:
        score += 4
        reasons.append("reserva_online_no_visible")
    if quality >= 70 and priority >= 70 and contact_confidence >= 0.85:
        score += 7
        reasons.append("perfil_cierre_coherente")

    commercial_pain = _commercial_pain(result, plan)
    if not commercial_pain:
        closing_blocks.append("sin_dolor_comercial")

    if hard_blocks:
        closing_blocks.extend(sorted(hard_blocks))
        score = 0
    if _looks_like_excluded_brand(result):
        closing_blocks.append("marca_o_cadena_poco_apta")
        score = 0
    if result.get("country") not in {"ES", "PT"}:
        closing_blocks.append("pais_fuera_de_objetivo")
    if phone and not is_mobile_es_pt(phone) and result.get("_channel") == "whatsapp":
        closing_blocks.append("telefono_no_whatsapp")

    score = max(0, min(100, score))
    grade = _grade(score, closing_blocks)
    result.update(
        {
            "service_key": plan["service_key"],
            "service_label": plan["service_label"],
            "commercial_pain": commercial_pain,
            "closing_score": score,
            "closing_grade": grade,
            "closing_reasons": list(dict.fromkeys(reasons)),
            "closing_blocks": list(dict.fromkeys(closing_blocks)),
            "closing_sendable": grade in SENDABLE_GRADES and not closing_blocks,
        }
    )
    return result


def eligible_for_daily_outreach(lead: dict, channel: str = "whatsapp") -> bool:
    result = assess_closing_intent({**lead, "_channel": channel})
    if not result.get("closing_sendable"):
        return False
    if channel == "whatsapp":
        phone = re.sub(r"\D", "", str(result.get("telefono") or result.get("telefono_visible") or ""))
        return is_mobile_es_pt(phone)
    if channel == "email":
        return bool(str(result.get("email") or "").strip())
    if channel == "instagram":
        return bool(result.get("instagram") or result.get("instagram_handle"))
    return True


def _commercial_pain(lead: dict, plan: dict) -> str:
    key = plan["service_key"]
    if key == "bot_prospeccion":
        return "dependencia de busquedas manuales o suscripciones para conseguir clientes y oportunidades"
    if key == "whatsapp_agenda":
        return "consultas repetidas, citas sin cerrar y tiempo perdido respondiendo a mano"
    if key == "reservas_whatsapp":
        return "reservas que se pierden por respuesta lenta, llamadas ocupadas o dudas repetidas"
    if key == "ecommerce_ventas":
        return "producto visible, pero demasiada friccion entre interes, consulta y compra"
    if key == "bot_llamadas_agenda":
        return "llamadas y oportunidades que se enfrian cuando el equipo esta ocupado"
    if key == "captacion_proyectos":
        return "trabajo visual potente que no siempre se convierte en consultas de proyecto"
    if key == "captacion_digital":
        return "demanda que llega desde busqueda o redes y no encuentra un camino claro para convertir"
    return "conversaciones e interesados que se quedan sin filtrar, responder o agendar"


def _looks_like_excluded_brand(lead: dict) -> bool:
    text = " ".join(
        str(lead.get(key) or "").lower()
        for key in ("nombre", "web", "web_url_verified", "url", "domain")
    )
    return any(term in text for term in EXCLUDED_BRAND_TERMS)


def _grade(score: int, blocks: list[str]) -> str:
    if blocks:
        return "D" if any(item not in SOFT_WEB_BLOCKS for item in blocks) else "C"
    if score >= 82:
        return "A+"
    if score >= 72:
        return "A"
    if score >= 62:
        return "B"
    if score >= 48:
        return "C"
    return "D"


def _int(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


__all__ = ["assess_closing_intent", "eligible_for_daily_outreach"]
