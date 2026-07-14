# -*- coding: utf-8 -*-
"""Feedback loop from real outreach outcomes into future candidate ranking."""

from __future__ import annotations

from pathlib import Path

from outreach_analytics import summarize_whatsapp_outcomes


POSITIVE_REASONS = {"pide_precio", "pide_info", "quiere_demo", "quiere_llamada"}
NEGATIVE_REASONS = {
    "contacto_equivocado": -14,
    "ya_tiene_solucion": -8,
    "sin_interes": -7,
    "mal_momento": -4,
    "objecion_presupuesto": -5,
}


def service_learning_adjustments(
    campaign_db: str | Path,
    responses_path: str | Path,
    *,
    min_sent: int = 5,
    learning_window_days: int = 30,
) -> dict[str, int]:
    """Return service-level ranking adjustments learned from previous responses."""
    rows = summarize_whatsapp_outcomes(
        campaign_db,
        responses_path,
        limit=200,
        response_window_days=learning_window_days,
    )
    totals: dict[str, dict] = {}
    for row in rows:
        service = str(row.get("service_key") or "")
        if not service:
            continue
        bucket = totals.setdefault(
            service,
            {"sent": 0, "responded": 0, "hot": 0, "negative": 0, "reasons": {}},
        )
        bucket["sent"] += int(row.get("sent", 0) or 0)
        bucket["responded"] += int(row.get("responded", 0) or 0)
        bucket["hot"] += int(row.get("hot", 0) or 0)
        bucket["negative"] += int(row.get("negative", 0) or 0)
        for reason, count in dict(row.get("reasons") or {}).items():
            bucket["reasons"][reason] = bucket["reasons"].get(reason, 0) + int(count or 0)

    adjustments: dict[str, int] = {}
    for service, data in totals.items():
        sent = int(data["sent"])
        if sent < min_sent:
            continue
        responded = int(data["responded"])
        hot = int(data["hot"])
        negative = int(data["negative"])
        score = 0
        if sent:
            score += round((hot / sent) * 18)
            score += round((responded / sent) * 6)
            score -= round((negative / sent) * 12)
        for reason, count in dict(data["reasons"]).items():
            if reason in POSITIVE_REASONS:
                score += min(8, 3 * int(count))
            score += NEGATIVE_REASONS.get(reason, 0) * int(count)
        if score:
            adjustments[service] = max(-18, min(18, int(score)))
    return adjustments


def apply_learning_adjustment(lead: dict, adjustments: dict[str, int]) -> dict:
    """Attach a learned score without mutating the original lead."""
    result = dict(lead)
    service = str(result.get("service_key") or "")
    adjustment = int(adjustments.get(service, 0) or 0)
    base = int(result.get("closing_score", result.get("commercial_priority_score", 0)) or 0)
    result["learning_adjustment"] = adjustment
    result["learned_closing_score"] = max(0, min(100, base + adjustment))
    if adjustment:
        reasons = list(result.get("closing_reasons") or [])
        reasons.append(f"aprendizaje_servicio:{adjustment:+d}")
        result["closing_reasons"] = list(dict.fromkeys(reasons))
    return result


__all__ = ["apply_learning_adjustment", "service_learning_adjustments"]
