from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "si", "sí"}


def _rate(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def calculate_funnel_metrics(rows: Iterable[Mapping[str, Any]]) -> dict[str, float | int]:
    materialized = list(rows)
    sent = sum(bool(str(row.get("sent_at") or "").strip()) for row in materialized)
    responses = sum(bool(str(row.get("response_at") or "").strip()) for row in materialized)
    conversations = sum(_truthy(row.get("conversation_started")) for row in materialized)
    calls = sum(_truthy(row.get("call_booked")) for row in materialized)
    proposals = sum(_truthy(row.get("proposal_sent")) for row in materialized)
    closed = sum(_truthy(row.get("closed_won")) for row in materialized)
    closed_value = sum(
        float(row.get("closed_value") or 0)
        for row in materialized
        if _truthy(row.get("closed_won"))
    )
    return {
        "records": len(materialized),
        "sent": sent,
        "responses": responses,
        "conversations": conversations,
        "calls": calls,
        "proposals": proposals,
        "closed_won": closed,
        "closed_value": closed_value,
        "response_rate": _rate(responses, sent),
        "conversation_rate": _rate(conversations, sent),
        "call_rate": _rate(calls, sent),
        "proposal_rate": _rate(proposals, sent),
        "close_rate": _rate(closed, sent),
    }


__all__ = ["calculate_funnel_metrics"]
