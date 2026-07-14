# -*- coding: utf-8 -*-
"""Small outcome analytics for outreach learning.

This does not decide by itself yet. It gives the operator and future scoring
logic a clean view of which service angles are getting sent and answered.
"""

from __future__ import annotations

import json
import sqlite3
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

from lead_guard import normalize_phone
from service_intelligence import diagnose_offer


SENT_STATES = {"submitted", "confirmed", "send_unknown", "manual_review"}
HOT_STATES = {"CALIENTE", "INTERESADO"}
NEGATIVE_STATES = {"NO"}
REASON_LABELS = {
    "pide_precio": "preguntan precio",
    "pide_info": "piden informacion",
    "quiere_demo": "quieren ver demo/ejemplo",
    "quiere_llamada": "piden llamada",
    "contacto_equivocado": "contacto equivocado",
    "ya_tiene_solucion": "ya tienen solucion",
    "sin_interes": "no les interesa",
    "mal_momento": "mal momento",
    "objecion_presupuesto": "objecion de presupuesto",
    "respuesta_automatica": "respuesta automatica",
    "interes_general": "interes general",
    "objecion_generica": "objecion generica",
    "sin_motivo_claro": "sin motivo claro",
}


def summarize_whatsapp_outcomes(
    campaign_db: str | Path,
    responses_path: str | Path,
    *,
    limit: int = 8,
    response_window_days: int | None = None,
) -> list[dict]:
    db_path = Path(campaign_db)
    if not db_path.exists():
        return []
    responses = _load_responses(Path(responses_path))
    rows = _load_candidate_rows(db_path)
    groups: dict[tuple[str, str], dict] = {}
    for row in rows:
        payload = _json_dict(row.get("payload_json"))
        service_key = str(payload.get("service_key") or diagnose_offer(payload)["service_key"])
        service_label = str(payload.get("service_label") or diagnose_offer(payload)["service_label"])
        grade = str(payload.get("closing_grade") or "?")
        key = (service_key, grade)
        group = groups.setdefault(
            key,
            {
                "service_key": service_key,
                "service_label": service_label,
                "closing_grade": grade,
                "approved": 0,
                "sent": 0,
                "responded": 0,
                "hot": 0,
                "negative": 0,
                "reasons": {},
            },
        )
        group["approved"] += 1
        state = str(row.get("state") or "")
        if state in SENT_STATES:
            group["sent"] += 1
        phone = normalize_phone(row.get("phone"))
        response = responses.get(phone)
        if response and response_window_days is not None:
            if not _is_recent_response(response, response_window_days):
                response = None
        if response:
            group["responded"] += 1
            response_state = str(response.get("estado") or "").upper()
            reason = str(response.get("response_reason") or "").strip()
            if not reason:
                reason = classify_response_reason(
                    response.get("ultimo_cliente") or response.get("texto") or "",
                    response_state,
                )
            group["reasons"][reason] = group["reasons"].get(reason, 0) + 1
            if response_state in HOT_STATES:
                group["hot"] += 1
            if response_state in NEGATIVE_STATES:
                group["negative"] += 1
    summaries = []
    for group in groups.values():
        sent = max(0, int(group["sent"]))
        responded = max(0, int(group["responded"]))
        hot = max(0, int(group["hot"]))
        reasons = dict(group.get("reasons") or {})
        group["top_reason"] = _top_reason(reasons)
        group["top_reason_label"] = REASON_LABELS.get(group["top_reason"], group["top_reason"])
        group["response_rate"] = round(responded / sent, 3) if sent else 0.0
        group["hot_rate"] = round(hot / sent, 3) if sent else 0.0
        summaries.append(group)
    summaries.sort(
        key=lambda item: (
            item["hot_rate"],
            item["response_rate"],
            item["sent"],
            item["approved"],
        ),
        reverse=True,
    )
    return summaries[: max(0, int(limit))]


def render_whatsapp_learning(rows: list[dict]) -> str:
    if not rows:
        return "Sin datos suficientes de campañas WhatsApp para aprender todavía."
    lines = ["Aprendizaje WhatsApp por servicio:"]
    for row in rows:
        lines.append(
            "- {service} [{grade}]: enviados {sent}, respuestas {responded}, calientes {hot}, no {negative} ({rate:.0%}){reason}".format(
                service=row.get("service_label") or row.get("service_key"),
                grade=row.get("closing_grade") or "?",
                sent=int(row.get("sent", 0) or 0),
                responded=int(row.get("responded", 0) or 0),
                hot=int(row.get("hot", 0) or 0),
                negative=int(row.get("negative", 0) or 0),
                rate=float(row.get("response_rate", 0) or 0),
                reason=(
                    f"; motivo: {row.get('top_reason_label')}"
                    if row.get("top_reason") and row.get("top_reason") != "sin_motivo_claro"
                    else ""
                ),
            )
        )
    return "\n".join(lines)


def classify_response_reason(text: str, state: str = "") -> str:
    """Classify why a prospect replied, so outreach can learn from real objections."""
    clean = _normalize_text(text)
    status = str(state or "").upper()
    if any(
        term in clean
        for term in (
            "no somos",
            "no es la tienda",
            "no es este negocio",
            "empresa no existe",
            "numero equivocado",
            "contacto equivocado",
            "wrong number",
            "wrong contact",
        )
    ):
        return "contacto_equivocado"
    if any(term in clean for term in ("ya tenemos", "ya tengo", "tenemos web", "tengo web", "tenemos agencia", "equipo interno")):
        return "ya_tiene_solucion"
    if any(term in clean for term in ("precio", "cuanto", "presupuesto", "tarifa", "coste", "costo", "vale?")):
        return "pide_precio" if status in HOT_STATES else "objecion_presupuesto"
    if any(term in clean for term in ("llam", "hablar", "reunion", "agenda", "telefono")):
        return "quiere_llamada"
    if any(term in clean for term in ("info", "informacion", "enviame", "mandame", "pasame", "detalles")):
        return "pide_info"
    if any(term in clean for term in ("demo", "ejemplo", "preview", "boceto", "verlo")):
        return "quiere_demo"
    if any(term in clean for term in ("ahora no", "mas adelante", "otro momento", "no es el momento")):
        return "mal_momento"
    if any(term in clean for term in ("no interesa", "no me interesa", "no gracias", "dejad", "baja")):
        return "sin_interes"
    if any(term in clean for term in ("automatic", "vacaciones", "fuera de la oficina", "out of office")):
        return "respuesta_automatica"
    if status in HOT_STATES:
        return "interes_general"
    if status == "OBJECION":
        return "objecion_generica"
    return "sin_motivo_claro"


def _load_candidate_rows(db_path: Path) -> list[dict]:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        return [
            dict(row)
            for row in connection.execute(
                """
                SELECT phone, state, payload_json
                FROM candidates
                """
            )
        ]
    finally:
        connection.close()


def _load_responses(path: Path) -> dict[str, dict]:
    data = _json_dict(path.read_text(encoding="utf-8") if path.exists() else "{}")
    return {
        normalize_phone(phone): value
        for phone, value in data.items()
        if normalize_phone(phone) and isinstance(value, dict)
    }


def _json_dict(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    try:
        data = json.loads(raw or "{}")
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _top_reason(reasons: dict[str, int]) -> str:
    if not reasons:
        return ""
    return sorted(reasons.items(), key=lambda item: (item[1], item[0]), reverse=True)[0][0]


def _is_recent_response(response: dict, window_days: int) -> bool:
    raw = str(response.get("fecha") or response.get("date") or "").strip()
    if not raw:
        return True
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return True
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(0, int(window_days)))
    return parsed >= cutoff


def _normalize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(text or ""))
    without_accents = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return without_accents.lower()


__all__ = ["classify_response_reason", "summarize_whatsapp_outcomes", "render_whatsapp_learning"]
