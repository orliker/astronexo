# -*- coding: utf-8 -*-
"""Legacy adapter around the evidence-based commercial diagnosis."""

from __future__ import annotations

from commercial_diagnosis import diagnose_commercial_need


CTA_ASSETS = {
    "no_target": "",
    "bot_prospeccion": "demo corta del flujo de prospeccion",
    "whatsapp_instagram": "mini mapa de agenda por WhatsApp e Instagram",
    "call_automation": "mini flujo de llamada y agenda",
    "ecommerce_recovery": "mini propuesta de mejora del checkout o recuperacion",
    "captacion_local": "nota breve de captacion local con landing",
    "seo_local": "nota breve de SEO local y ficha",
    "web_conversion": "nota visual corta de conversion",
    "business_app": "demo corta del portal o app interna",
    "automation_comercial": "nota breve de automatizacion",
    "menu_qr_experiencia": "demo de carta QR hecha con su propia carta",
}

AVOID_NOTES = {
    "no_target": "lead excluido del targeting actual",
    "bot_prospeccion": "no venderlo como una web; venderlo como maquina comercial",
    "whatsapp_instagram": "no hablar de web como centro; hablar de agenda, mensajes y conversion",
    "call_automation": "pedir por operaciones o gerencia, no por quien toca la web",
    "ecommerce_recovery": "no hablar con el tecnico web; hablar con direccion o ventas",
    "captacion_local": "no vender una web generica; hablar de captar mejor la demanda local ya existente",
    "seo_local": "no inventar fallos tecnicos; hablar solo de visibilidad local observable",
    "web_conversion": "no ofrecer arreglos sueltos; hablar de conversion y siguiente paso comercial",
    "business_app": "no hablar con el mantenedor web; hablar con operaciones o gerencia",
    "automation_comercial": "no vender webs por defecto",
    "menu_qr_experiencia": "PROHIBIDO mencionar reservas o citas: este negocio atiende sin reserva; hablar de carta, ticket medio y resenas",
}
LEGACY_SERVICE_KEYS = {
    "whatsapp_instagram": "whatsapp_agenda",
    "ecommerce_recovery": "ecommerce_ventas",
    "call_automation": "bot_llamadas_agenda",
}


def diagnose_offer(lead: dict) -> dict:
    diagnosis = diagnose_commercial_need(lead)
    if diagnosis.service_key == "no_target":
        return {
            "service_key": "no_target",
            "diagnosis_service_key": "no_target",
            "service_label": "",
            "pain_point": "",
            "benefit": "",
            "cta_asset": "",
            "avoid": AVOID_NOTES["no_target"],
            "observed_evidence": [],
            "expected_outcome": "",
            "decision_maker": "",
            "confidence": diagnosis.confidence,
            "claim_mode": diagnosis.claim_mode,
        }
    legacy_key = LEGACY_SERVICE_KEYS.get(diagnosis.service_key, diagnosis.service_key)
    return {
        "service_key": legacy_key,
        "diagnosis_service_key": diagnosis.service_key,
        "service_label": diagnosis.service_label,
        "pain_point": diagnosis.pain_hypothesis,
        "benefit": diagnosis.expected_outcome,
        "cta_asset": CTA_ASSETS.get(diagnosis.service_key, "nota breve de automatizacion"),
        "avoid": AVOID_NOTES.get(diagnosis.service_key, "no vender webs por defecto"),
        "observed_evidence": list(diagnosis.observed_evidence),
        "expected_outcome": diagnosis.expected_outcome,
        "decision_maker": diagnosis.decision_maker,
        "confidence": diagnosis.confidence,
        "claim_mode": diagnosis.claim_mode,
    }


__all__ = ["diagnose_offer"]
