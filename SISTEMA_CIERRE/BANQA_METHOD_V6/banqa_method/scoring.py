from __future__ import annotations

from dataclasses import replace
from typing import Any

from .models import BanqaProfile

_DIMENSION_WEIGHTS = {
    "potential_economic": 20,
    "premium_visual_fit": 15,
    "web_mismatch_signal": 15,
    "expansion_signal": 15,
    "multi_service_signal": 10,
    "trust_signal": 10,
    "conversion_signal": 10,
    "access_signal": 5,
}
_GENERIC_ANGLES = {
    "evidence_led_outreach",
    "generic",
    "generic_outreach",
    "general",
    "none",
    "n/a",
    "sin_angulo",
    "unknown",
}
_ANGLE_SIGNAL_MATCHERS = {
    "web_mismatch_signal": ("web_mismatch", "web_gap"),
    "expansion_signal": ("expansion",),
    "multi_service_signal": ("multi_service",),
    "premium_visual_fit": ("premium_visual", "visual_premium"),
    "trust_signal": ("trust",),
    "conversion_signal": ("conversion",),
}


def _clamp_unit(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0
    return max(0.0, min(1.0, float(value)))


def _signal(profile: BanqaProfile, field_name: str) -> float:
    return _clamp_unit(getattr(profile, field_name, None))


def _potential_economic_signal(profile: BanqaProfile) -> float:
    explicit_signal = _clamp_unit(getattr(profile, "potential_economic_signal", None))
    if explicit_signal > 0.0:
        return explicit_signal

    expansion = _signal(profile, "expansion_signal")
    multi_service = _signal(profile, "multi_service_signal")
    conversion = _signal(profile, "conversion_signal")
    trust = _signal(profile, "trust_signal")
    access = _signal(profile, "access_signal")

    derived = (
        expansion * 0.35
        + multi_service * 0.25
        + conversion * 0.20
        + trust * 0.10
        + access * 0.10
    )
    return round(min(1.0, derived), 4)


def _evidence_quality(profile: BanqaProfile) -> float:
    explicit_quality = getattr(profile, "evidence_quality", None)
    if explicit_quality is not None:
        return round(_clamp_unit(explicit_quality), 2)
    if not profile.evidence:
        return 0.0
    average = sum(_clamp_unit(item.confidence) for item in profile.evidence) / len(profile.evidence)
    return round(average, 2)


def _usable_evidence_count(profile: BanqaProfile) -> int:
    return sum(1 for item in profile.evidence if _clamp_unit(item.confidence) >= 0.6)


def _has_specific_angle(profile: BanqaProfile) -> bool:
    raw_angle = getattr(profile, "outreach_angle", None) or profile.angle
    normalized = raw_angle.strip().lower()
    if normalized in _GENERIC_ANGLES:
        return False
    for field_name, matchers in _ANGLE_SIGNAL_MATCHERS.items():
        if _signal(profile, field_name) <= 0.0:
            continue
        if any(matcher in normalized for matcher in matchers):
            return True
    return False


def _has_critical_blocks(profile: BanqaProfile) -> bool:
    raw_blocks = getattr(profile, "critical_blocks", ())
    if raw_blocks is None:
        return False
    if isinstance(raw_blocks, str):
        return bool(raw_blocks.strip())
    try:
        return any(str(block).strip() for block in raw_blocks)
    except TypeError:
        return False


def _preview_signal_present(profile: BanqaProfile) -> bool:
    return any(
        _signal(profile, field_name) > 0.0
        for field_name in ("web_mismatch_signal", "expansion_signal", "multi_service_signal")
    )


def _score_total(profile: BanqaProfile) -> int:
    weighted_total = 0.0
    weighted_total += _potential_economic_signal(profile) * _DIMENSION_WEIGHTS["potential_economic"]
    for field_name, weight in _DIMENSION_WEIGHTS.items():
        if field_name == "potential_economic":
            continue
        weighted_total += _signal(profile, field_name) * weight
    return max(0, min(100, int(round(weighted_total))))


def _apply_evidence_quality_multiplier(raw_score: int, evidence_quality: float) -> int:
    """
    Keep the BANQA score in the 0-100 range while making evidence quality a real multiplier.
    final_score = round(raw_score * (0.70 + 0.30 * evidence_quality))
    """

    multiplier = 0.70 + 0.30 * evidence_quality
    return max(0, min(100, int(round(raw_score * multiplier))))


def _next_state(
    *,
    score: int,
    evidence_quality: float,
    usable_evidence_count: int,
    has_specific_angle: bool,
    has_critical_blocks: bool,
) -> str:
    if has_critical_blocks or score < 50:
        return "DESCARTAR"
    if score >= 75 and evidence_quality >= 0.70 and usable_evidence_count >= 2 and has_specific_angle:
        return "ENVIAR_HOY"
    return "GUARDAR"


def _build_notes(
    *,
    raw_score: int,
    score: int,
    state: str,
    evidence_quality: float,
    usable_evidence_count: int,
    preview_recommended: bool,
) -> str:
    preview_text = "yes" if preview_recommended else "no"
    multiplier = 0.70 + 0.30 * evidence_quality
    return (
        f"BANQA raw score {raw_score}/100 -> final score {score}/100 using evidence multiplier {multiplier:.3f}. "
        f"State {state}. Evidence quality {evidence_quality:.2f} "
        f"with {usable_evidence_count} usable evidence items. Preview {preview_text}."
    )


def score_profile(profile: BanqaProfile) -> BanqaProfile:
    if not isinstance(profile, BanqaProfile):
        raise ValueError("profile must be a BanqaProfile instance")

    raw_score = _score_total(profile)
    evidence_quality = _evidence_quality(profile)
    score = _apply_evidence_quality_multiplier(raw_score, evidence_quality)
    usable_evidence_count = _usable_evidence_count(profile)
    has_specific_angle = _has_specific_angle(profile)
    has_critical_blocks = _has_critical_blocks(profile)
    state = _next_state(
        score=score,
        evidence_quality=evidence_quality,
        usable_evidence_count=usable_evidence_count,
        has_specific_angle=has_specific_angle,
        has_critical_blocks=has_critical_blocks,
    )
    preview_recommended = (
        state == "ENVIAR_HOY"
        and has_specific_angle
        and score >= 80
        and evidence_quality >= 0.75
        and usable_evidence_count >= 2
        and _preview_signal_present(profile)
    )

    return replace(
        profile,
        score=score,
        state=state,
        preview_recommended=preview_recommended,
        evidence_quality=evidence_quality,
        notes=_build_notes(
            raw_score=raw_score,
            score=score,
            state=state,
            evidence_quality=evidence_quality,
            usable_evidence_count=usable_evidence_count,
            preview_recommended=preview_recommended,
        ),
    )


__all__ = ["score_profile"]
