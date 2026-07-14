from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .models import CANONICAL_CRITICAL_BLOCKS, BanqaProfile, Evidence, normalize_critical_block

_SIGNAL_NAMES = (
    "premium_visual_fit",
    "expansion_signal",
    "web_mismatch_signal",
    "multi_service_signal",
    "trust_signal",
    "conversion_signal",
    "access_signal",
)


def _clean_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def _clean_sequence(value: Any) -> tuple[str, ...]:
    if value is None or isinstance(value, (str, bytes)) or isinstance(value, Mapping):
        return tuple()
    items: list[str] = []
    for item in value:
        cleaned = _clean_text(item)
        if cleaned:
            items.append(cleaned)
    return tuple(items)


def _clean_critical_blocks(value: Any) -> tuple[str, ...]:
    raw_blocks = _clean_sequence(value)
    critical_blocks: list[str] = []
    for raw_block in raw_blocks:
        try:
            normalized = normalize_critical_block(raw_block)
        except ValueError:
            continue
        if normalized in CANONICAL_CRITICAL_BLOCKS and normalized not in critical_blocks:
            critical_blocks.append(normalized)
    return tuple(critical_blocks)


def _clamp_confidence(value: Any, *, fallback: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return fallback
    number = float(value)
    if number < 0.0:
        return 0.0
    if number > 1.0:
        return 1.0
    return number


def _signal_strength_from_packet(packet: Mapping[str, Any], *, fallback: float) -> float:
    return _clamp_confidence(packet.get("signal_strength"), fallback=fallback)


def _stable_shadow_source(lead_id: str, evidence_index: int) -> str:
    return f"shadow://{lead_id}/evidence/{evidence_index}"


def _make_evidence(
    *,
    lead_id: str,
    evidence_index: int,
    kind: str,
    text: str,
    safe_claim: str,
    source_url: str | None,
    confidence: float,
    observed_at: str,
) -> Evidence:
    effective_source = source_url
    effective_confidence = confidence
    if not effective_source:
        effective_source = _stable_shadow_source(lead_id, evidence_index)
        effective_confidence = round(min(confidence, 0.7) * 0.8, 2)
    return Evidence(
        evidence_id=f"{lead_id}_ev_{evidence_index:03d}",
        kind=kind,
        text=text,
        safe_claim=safe_claim,
        source_url=effective_source,
        confidence=effective_confidence,
        observed_at=observed_at,
    )


def _top_signal_name(signals: Mapping[str, float]) -> str:
    return max(_SIGNAL_NAMES, key=lambda name: signals[name])


def _compute_outreach_angle(signals: Mapping[str, float]) -> str:
    if signals["premium_visual_fit"] >= 0.7 and signals["web_mismatch_signal"] >= 0.7:
        return "premium_visual_and_web_gap"
    if signals["expansion_signal"] >= 0.7 and signals["multi_service_signal"] >= 0.7:
        return "expansion_and_multi_service"
    return "evidence_led_outreach"


def _compute_suggested_channel(lead: Mapping[str, Any], signals: Mapping[str, float]) -> str:
    if _clean_text(lead.get("contact_email")) or _clean_text(lead.get("email")):
        return "email"
    if _clean_text(lead.get("whatsapp_phone")) or _clean_text(lead.get("phone")):
        return "whatsapp"
    if _clean_text(lead.get("instagram_url")) or _clean_text(lead.get("instagram")):
        return "instagram"
    return "email"


def _compute_first_message_type(signals: Mapping[str, float]) -> str:
    if signals["web_mismatch_signal"] >= 0.7 or signals["conversion_signal"] >= 0.7:
        return "audit_teaser"
    return "quick_question"


def _compute_followup_strategy(signals: Mapping[str, float], suggested_channel: str) -> str:
    if suggested_channel == "email" and signals["web_mismatch_signal"] >= 0.7:
        return "share_brief_audit_then_soft_followup"
    return "soft_followup_with_second_angle"


def _compute_recommended_offer(signals: Mapping[str, float]) -> str:
    if signals["web_mismatch_signal"] >= 0.7 and signals["premium_visual_fit"] >= 0.7:
        return "renovacion_web"
    if signals["conversion_signal"] >= 0.7:
        return "reservas_y_conversion"
    return "auditoria_digital"


def _compute_reason_for_contact(lead: Mapping[str, Any], signals: Mapping[str, float]) -> str | None:
    reasons: list[str] = []
    expansion_note = _clean_text(lead.get("expansion_note"))
    if expansion_note:
        reasons.append(expansion_note)
    web_gap_note = _clean_text(lead.get("web_gap_note"))
    if web_gap_note:
        reasons.append(web_gap_note)
    return " ".join(reasons[:2]) or None


def _compute_personalization_evidence(lead: Mapping[str, Any], evidence: Sequence[Evidence]) -> str | None:
    web_gap_note = _clean_text(lead.get("web_gap_note"))
    if web_gap_note:
        return web_gap_note
    if evidence:
        return evidence[0].safe_claim
    return None


def _normalize_expansion_claim(expansion_note: str) -> str:
    normalized = expansion_note.removesuffix(".")
    prefixes = (
        "The business announces ",
        "The company announces ",
        "The brand announces ",
    )
    for prefix in prefixes:
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix):]
            break
    return f"The lead explicitly mentions {normalized}."


def enrich_lead(lead: dict[str, Any]) -> BanqaProfile:
    if not isinstance(lead, dict):
        raise ValueError("lead must be a dictionary")

    lead_id = _clean_text(lead.get("lead_id")) or "shadow_lead"
    company_name = _clean_text(lead.get("company_name")) or "Unknown company"
    lead_observed_at = _clean_text(lead.get("observed_at")) or "1970-01-01T00:00:00+00:00"
    website_url = _clean_text(lead.get("website_url"))
    instagram_url = _clean_text(lead.get("instagram_url"))

    evidence: list[Evidence] = []
    seen_claims: set[str] = set()
    evidence_index = 1
    signals = {name: 0.0 for name in _SIGNAL_NAMES}
    critical_blocks = _clean_critical_blocks(lead.get("critical_blocks"))

    def push_evidence(
        *,
        kind: str,
        text: str | None,
        safe_claim: str | None,
        source_url: str | None,
        confidence: float,
        observed_at: str | None = lead_observed_at,
    ) -> None:
        nonlocal evidence_index
        cleaned_text = _clean_text(text)
        cleaned_claim = _clean_text(safe_claim)
        if not cleaned_text or not cleaned_claim or cleaned_claim in seen_claims:
            return
        evidence.append(
            _make_evidence(
                lead_id=lead_id,
                evidence_index=evidence_index,
                kind=kind,
                text=cleaned_text,
                safe_claim=cleaned_claim,
                source_url=source_url,
                confidence=confidence,
                observed_at=_clean_text(observed_at) or lead_observed_at,
            )
        )
        seen_claims.add(cleaned_claim)
        evidence_index += 1

    packets = lead.get("evidence_packets")
    if isinstance(packets, Sequence) and not isinstance(packets, (str, bytes)):
        for packet in packets:
            if not isinstance(packet, Mapping):
                continue
            packet_confidence = _clamp_confidence(packet.get("confidence"), fallback=0.75)
            push_evidence(
                kind=_clean_text(packet.get("kind")) or "evidence_packet",
                text=packet.get("text"),
                safe_claim=packet.get("safe_claim"),
                source_url=_clean_text(packet.get("source_url")),
                confidence=packet_confidence,
                observed_at=_clean_text(packet.get("observed_at")) or lead_observed_at,
            )
            packet_signals = _clean_sequence(packet.get("signals"))
            default_strength = 0.8 if _clean_text(packet.get("source_url")) else 0.7
            strength = _signal_strength_from_packet(packet, fallback=default_strength)
            for signal_name in packet_signals:
                if signal_name in signals:
                    signals[signal_name] = max(signals[signal_name], strength)

    brand_visual_style = _clean_text(lead.get("brand_visual_style"))
    if brand_visual_style:
        source_url = instagram_url or website_url
        push_evidence(
            kind="explicit_brand_visual_style",
            text=f"The lead describes the brand visual style as {brand_visual_style}.",
            safe_claim=f"The lead explicitly describes the brand visual style as {brand_visual_style}.",
            source_url=source_url,
            confidence=0.82,
        )
        lowered_style = brand_visual_style.lower()
        if any(keyword in lowered_style for keyword in ("premium", "editorial", "luxury", "high-end")):
            signals["premium_visual_fit"] = max(signals["premium_visual_fit"], 0.85)

    expansion_note = _clean_text(lead.get("expansion_note"))
    if expansion_note:
        push_evidence(
            kind="explicit_expansion_note",
            text=expansion_note,
            safe_claim=_normalize_expansion_claim(expansion_note),
            source_url=website_url,
            confidence=0.86,
        )
        signals["expansion_signal"] = max(signals["expansion_signal"], 0.85)

    web_gap_note = _clean_text(lead.get("web_gap_note"))
    if web_gap_note:
        push_evidence(
            kind="explicit_web_gap_note",
            text=web_gap_note,
            safe_claim=web_gap_note,
            source_url=website_url,
            confidence=0.83,
        )
        signals["web_mismatch_signal"] = max(signals["web_mismatch_signal"], 0.9)

    services = _clean_sequence(lead.get("services"))
    if len(services) >= 2:
        signals["multi_service_signal"] = 1.0

    testimonials_count = lead.get("testimonials_count")
    if isinstance(testimonials_count, int) and not isinstance(testimonials_count, bool) and testimonials_count > 0:
        push_evidence(
            kind="explicit_testimonials_count",
            text=f"The lead reports {testimonials_count} testimonials or client proof points.",
            safe_claim=f"The lead explicitly reports {testimonials_count} client testimonials.",
            source_url=website_url,
            confidence=0.78,
        )
        trust_signal = min(0.9, 0.5 + min(testimonials_count, 20) * 0.02)
        signals["trust_signal"] = max(signals["trust_signal"], round(trust_signal, 2))

    if _clean_text(lead.get("booking_url")):
        push_evidence(
            kind="explicit_booking_path",
            text="The lead provides a dedicated booking or inquiry path.",
            safe_claim="The lead has a dedicated booking or inquiry page.",
            source_url=_clean_text(lead.get("booking_url")),
            confidence=0.81,
        )
        signals["conversion_signal"] = max(signals["conversion_signal"], 0.8)

    contact_role = _clean_text(lead.get("contact_role"))
    if contact_role:
        normalized_role = contact_role.lower()
        if "founder" in normalized_role or "owner" in normalized_role or "director" in normalized_role:
            push_evidence(
                kind="explicit_contact_role",
                text=f"The lead identifies a {contact_role} as the contact point.",
                safe_claim=f"The lead identifies a {contact_role.lower()} contact.",
                source_url=website_url,
                confidence=0.76,
            )
            signals["access_signal"] = max(signals["access_signal"], 0.8)
        else:
            signals["access_signal"] = max(signals["access_signal"], 0.6)

    if signals["trust_signal"] == 0.0 and (_clean_text(lead.get("instagram_url")) or website_url):
        signals["trust_signal"] = 0.55

    evidence_quality = 0.0
    if evidence:
        evidence_quality = round(sum(item.confidence for item in evidence) / len(evidence), 2)

    outreach_angle = _compute_outreach_angle(signals)
    suggested_channel = _compute_suggested_channel(lead, signals)
    reason_for_contact = _compute_reason_for_contact(lead, signals)
    personalization_evidence = _compute_personalization_evidence(lead, evidence)

    return BanqaProfile(
        lead_id=lead_id,
        company_name=company_name,
        state="GUARDAR",
        score=0,
        angle=outreach_angle,
        recommended_channel=suggested_channel,
        evidence=tuple(evidence),
        preview_recommended=False,
        notes="Pending scoring; enriched from explicit evidence only.",
        critical_blocks=critical_blocks,
        premium_visual_fit=round(signals["premium_visual_fit"], 2),
        expansion_signal=round(signals["expansion_signal"], 2),
        web_mismatch_signal=round(signals["web_mismatch_signal"], 2),
        multi_service_signal=round(signals["multi_service_signal"], 2),
        trust_signal=round(signals["trust_signal"], 2),
        conversion_signal=round(signals["conversion_signal"], 2),
        access_signal=round(signals["access_signal"], 2),
        evidence_quality=evidence_quality,
        reason_for_contact=reason_for_contact,
        personalization_evidence=personalization_evidence,
        outreach_angle=outreach_angle,
        suggested_channel=suggested_channel,
        first_message_type=_compute_first_message_type(signals),
        followup_strategy=_compute_followup_strategy(signals, suggested_channel),
        recommended_offer=_compute_recommended_offer(signals),
    )


__all__ = ["enrich_lead"]
