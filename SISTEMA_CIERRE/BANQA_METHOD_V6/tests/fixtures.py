from __future__ import annotations

from copy import deepcopy
from typing import Any


def evidence_payload() -> dict[str, Any]:
    return {
        "evidence_id": "ev_001",
        "kind": "official_web",
        "text": "La web muestra una dirección de arte cuidada y fotografías editoriales.",
        "safe_claim": "La web muestra un enfoque visual premium.",
        "source_url": "https://example.com/atelier-nova",
        "confidence": 0.92,
        "observed_at": "2026-06-19T09:30:00+01:00",
    }


def _secondary_evidence_payload() -> dict[str, Any]:
    return {
        "evidence_id": "ev_002",
        "kind": "instagram_profile",
        "text": "El perfil mantiene una estética coherente con el posicionamiento visual.",
        "safe_claim": "El perfil mantiene coherencia visual con la marca.",
        "source_url": "https://example.com/atelier-nova/instagram",
        "confidence": 0.84,
        "observed_at": "2026-06-19T09:31:00+01:00",
    }


def profile_payload() -> dict[str, Any]:
    return {
        "lead_id": "lead_001",
        "company_name": "Atelier Nova",
        "state": "ENVIAR_HOY",
        "score": 84,
        "angle": "visual_premium_and_web_gap",
        "recommended_channel": "email",
        "evidence": [evidence_payload(), _secondary_evidence_payload()],
        "preview_recommended": True,
        "notes": "El perfil tiene suficiente evidencia para un contacto de alto fit.",
    }


def message_draft_payload() -> dict[str, Any]:
    return {
        "channel": "email",
        "subject": "Una idea para Atelier Nova",
        "body": (
            "Hola, me llamó la atención la coherencia visual de vuestra presencia y cómo "
            "podría aprovecharse mejor la web para convertir esa primera impresión en más "
            "conversaciones comerciales."
        ),
        "evidence_ids": ["ev_001", "ev_002"],
        "preview": "Vi una presencia visual muy sólida y una oportunidad clara de conversión.",
        "language": "es",
    }


def shadow_result_payload() -> dict[str, Any]:
    return {
        "lead_id": "lead_001",
        "state": "ENVIAR_HOY",
        "profile": profile_payload(),
        "generated_at": "2026-06-19T09:45:00+01:00",
        "drafts": [message_draft_payload()],
    }


def invalid_profile_state_payload() -> dict[str, Any]:
    payload = deepcopy(profile_payload())
    payload["state"] = "SEND_NOW"
    return payload


def invalid_draft_channel_payload() -> dict[str, Any]:
    payload = deepcopy(message_draft_payload())
    payload["channel"] = "sms"
    return payload


def invalid_evidence_confidence_payload() -> dict[str, Any]:
    payload = deepcopy(evidence_payload())
    payload["confidence"] = 1.3
    return payload
