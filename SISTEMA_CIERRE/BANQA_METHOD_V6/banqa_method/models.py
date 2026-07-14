from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

CANONICAL_STATES = ("ENVIAR_HOY", "GUARDAR", "DESCARTAR")
CANONICAL_CHANNELS = ("email", "whatsapp", "instagram")
CANONICAL_CRITICAL_BLOCKS = (
    "explicit_do_not_contact",
    "legal_risk",
    "missing_contact_path",
    "outside_icp",
    "reputation_risk",
)


def _require_text(value: Any, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty")
    return cleaned


def _require_optional_text(value: Any, field_name: str) -> str | None:
    if value is None:
        return None
    return _require_text(value, field_name)


def _require_bool(value: Any, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean")
    return value


def _require_int(
    value: Any,
    field_name: str,
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if minimum is not None and value < minimum:
        raise ValueError(f"{field_name} must be >= {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{field_name} must be <= {maximum}")
    return value


def _require_float(
    value: Any,
    field_name: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a number")
    number = float(value)
    if minimum is not None and number < minimum:
        raise ValueError(f"{field_name} must be >= {minimum}")
    if maximum is not None and number > maximum:
        raise ValueError(f"{field_name} must be <= {maximum}")
    return number


def _require_optional_float(
    value: Any,
    field_name: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float | None:
    if value is None:
        return None
    return _require_float(value, field_name, minimum=minimum, maximum=maximum)


def _require_sequence(value: Any, field_name: str) -> tuple[Any, ...]:
    if value is None:
        return tuple()
    if isinstance(value, (str, bytes)) or isinstance(value, Mapping):
        raise ValueError(f"{field_name} must be a sequence")
    try:
        return tuple(value)
    except TypeError as exc:
        raise ValueError(f"{field_name} must be a sequence") from exc


def _normalize_slug(value: Any, field_name: str) -> str:
    cleaned = _require_text(value, field_name)
    normalized = cleaned.lower().replace("-", "_").replace(" ", "_")
    while "__" in normalized:
        normalized = normalized.replace("__", "_")
    return normalized


def normalize_critical_block(block: Any) -> str:
    normalized = _normalize_slug(block, "critical_block")
    if normalized not in CANONICAL_CRITICAL_BLOCKS:
        raise ValueError(f"critical_block must be one of {CANONICAL_CRITICAL_BLOCKS}")
    return normalized


def _require_critical_blocks(value: Any) -> tuple[str, ...]:
    blocks = _require_sequence(value, "critical_blocks")
    deduped: list[str] = []
    for block in blocks:
        normalized = normalize_critical_block(block)
        if normalized not in deduped:
            deduped.append(normalized)
    return tuple(deduped)


def normalize_state(state: Any) -> str:
    cleaned = _require_text(state, "state")
    if cleaned not in CANONICAL_STATES:
        raise ValueError(f"state must be one of {CANONICAL_STATES}")
    return cleaned


def normalize_channel(channel: Any) -> str:
    cleaned = _require_text(channel, "channel")
    if cleaned not in CANONICAL_CHANNELS:
        raise ValueError(f"channel must be one of {CANONICAL_CHANNELS}")
    return cleaned


@dataclass(frozen=True, slots=True)
class Evidence:
    evidence_id: str
    kind: str
    text: str
    safe_claim: str
    source_url: str
    confidence: float
    observed_at: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "evidence_id", _require_text(self.evidence_id, "evidence_id"))
        object.__setattr__(self, "kind", _require_text(self.kind, "kind"))
        object.__setattr__(self, "text", _require_text(self.text, "text"))
        object.__setattr__(self, "safe_claim", _require_text(self.safe_claim, "safe_claim"))
        object.__setattr__(self, "source_url", _require_text(self.source_url, "source_url"))
        object.__setattr__(
            self,
            "confidence",
            _require_float(self.confidence, "confidence", minimum=0.0, maximum=1.0),
        )
        object.__setattr__(self, "observed_at", _require_text(self.observed_at, "observed_at"))

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "Evidence":
        return cls(
            evidence_id=payload["evidence_id"],
            kind=payload["kind"],
            text=payload["text"],
            safe_claim=payload["safe_claim"],
            source_url=payload["source_url"],
            confidence=payload["confidence"],
            observed_at=payload["observed_at"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "kind": self.kind,
            "text": self.text,
            "safe_claim": self.safe_claim,
            "source_url": self.source_url,
            "confidence": self.confidence,
            "observed_at": self.observed_at,
        }


def _coerce_evidence(item: Any) -> Evidence:
    if isinstance(item, Evidence):
        return item
    if isinstance(item, Mapping):
        return Evidence.from_dict(item)
    raise ValueError("evidence items must be Evidence instances or mappings")


def _coerce_draft(item: Any) -> "MessageDraft":
    if isinstance(item, MessageDraft):
        return item
    if isinstance(item, Mapping):
        return MessageDraft.from_dict(item)
    raise ValueError("draft items must be MessageDraft instances or mappings")


@dataclass(frozen=True, slots=True)
class BanqaProfile:
    lead_id: str
    company_name: str
    state: str
    score: int
    angle: str
    recommended_channel: str
    evidence: tuple[Evidence, ...] = field(default_factory=tuple)
    preview_recommended: bool = False
    notes: str | None = None
    critical_blocks: tuple[str, ...] = field(default_factory=tuple)
    premium_visual_fit: float | None = None
    expansion_signal: float | None = None
    web_mismatch_signal: float | None = None
    multi_service_signal: float | None = None
    trust_signal: float | None = None
    conversion_signal: float | None = None
    access_signal: float | None = None
    evidence_quality: float | None = None
    reason_for_contact: str | None = None
    personalization_evidence: str | None = None
    outreach_angle: str | None = None
    suggested_channel: str | None = None
    first_message_type: str | None = None
    followup_strategy: str | None = None
    recommended_offer: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "lead_id", _require_text(self.lead_id, "lead_id"))
        object.__setattr__(self, "company_name", _require_text(self.company_name, "company_name"))
        object.__setattr__(self, "state", normalize_state(self.state))
        object.__setattr__(self, "score", _require_int(self.score, "score", minimum=0, maximum=100))
        object.__setattr__(self, "angle", _require_text(self.angle, "angle"))
        object.__setattr__(self, "recommended_channel", normalize_channel(self.recommended_channel))
        evidence_items = _require_sequence(self.evidence, "evidence")
        object.__setattr__(
            self,
            "evidence",
            tuple(_coerce_evidence(item) for item in evidence_items),
        )
        object.__setattr__(
            self,
            "preview_recommended",
            _require_bool(self.preview_recommended, "preview_recommended"),
        )
        object.__setattr__(self, "notes", _require_optional_text(self.notes, "notes"))
        object.__setattr__(self, "critical_blocks", _require_critical_blocks(self.critical_blocks))
        object.__setattr__(
            self,
            "premium_visual_fit",
            _require_optional_float(self.premium_visual_fit, "premium_visual_fit", minimum=0.0, maximum=1.0),
        )
        object.__setattr__(
            self,
            "expansion_signal",
            _require_optional_float(self.expansion_signal, "expansion_signal", minimum=0.0, maximum=1.0),
        )
        object.__setattr__(
            self,
            "web_mismatch_signal",
            _require_optional_float(self.web_mismatch_signal, "web_mismatch_signal", minimum=0.0, maximum=1.0),
        )
        object.__setattr__(
            self,
            "multi_service_signal",
            _require_optional_float(self.multi_service_signal, "multi_service_signal", minimum=0.0, maximum=1.0),
        )
        object.__setattr__(
            self,
            "trust_signal",
            _require_optional_float(self.trust_signal, "trust_signal", minimum=0.0, maximum=1.0),
        )
        object.__setattr__(
            self,
            "conversion_signal",
            _require_optional_float(self.conversion_signal, "conversion_signal", minimum=0.0, maximum=1.0),
        )
        object.__setattr__(
            self,
            "access_signal",
            _require_optional_float(self.access_signal, "access_signal", minimum=0.0, maximum=1.0),
        )
        object.__setattr__(
            self,
            "evidence_quality",
            _require_optional_float(self.evidence_quality, "evidence_quality", minimum=0.0, maximum=1.0),
        )
        object.__setattr__(
            self,
            "reason_for_contact",
            _require_optional_text(self.reason_for_contact, "reason_for_contact"),
        )
        object.__setattr__(
            self,
            "personalization_evidence",
            _require_optional_text(self.personalization_evidence, "personalization_evidence"),
        )
        object.__setattr__(
            self,
            "outreach_angle",
            _require_optional_text(self.outreach_angle, "outreach_angle"),
        )
        suggested_channel = self.suggested_channel
        if suggested_channel is not None:
            suggested_channel = normalize_channel(suggested_channel)
        object.__setattr__(self, "suggested_channel", suggested_channel)
        object.__setattr__(
            self,
            "first_message_type",
            _require_optional_text(self.first_message_type, "first_message_type"),
        )
        object.__setattr__(
            self,
            "followup_strategy",
            _require_optional_text(self.followup_strategy, "followup_strategy"),
        )
        object.__setattr__(
            self,
            "recommended_offer",
            _require_optional_text(self.recommended_offer, "recommended_offer"),
        )

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "BanqaProfile":
        return cls(
            lead_id=payload["lead_id"],
            company_name=payload["company_name"],
            state=payload["state"],
            score=payload["score"],
            angle=payload["angle"],
            recommended_channel=payload["recommended_channel"],
            evidence=payload.get("evidence", ()),
            preview_recommended=payload.get("preview_recommended", False),
            notes=payload.get("notes"),
            critical_blocks=payload.get("critical_blocks", ()),
            premium_visual_fit=payload.get("premium_visual_fit"),
            expansion_signal=payload.get("expansion_signal"),
            web_mismatch_signal=payload.get("web_mismatch_signal"),
            multi_service_signal=payload.get("multi_service_signal"),
            trust_signal=payload.get("trust_signal"),
            conversion_signal=payload.get("conversion_signal"),
            access_signal=payload.get("access_signal"),
            evidence_quality=payload.get("evidence_quality"),
            reason_for_contact=payload.get("reason_for_contact"),
            personalization_evidence=payload.get("personalization_evidence"),
            outreach_angle=payload.get("outreach_angle"),
            suggested_channel=payload.get("suggested_channel"),
            first_message_type=payload.get("first_message_type"),
            followup_strategy=payload.get("followup_strategy"),
            recommended_offer=payload.get("recommended_offer"),
        )

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "lead_id": self.lead_id,
            "company_name": self.company_name,
            "state": self.state,
            "score": self.score,
            "angle": self.angle,
            "recommended_channel": self.recommended_channel,
            "evidence": [item.to_dict() for item in self.evidence],
            "preview_recommended": self.preview_recommended,
            "notes": self.notes,
        }
        if self.critical_blocks:
            payload["critical_blocks"] = list(self.critical_blocks)
        optional_fields = {
            "premium_visual_fit": self.premium_visual_fit,
            "expansion_signal": self.expansion_signal,
            "web_mismatch_signal": self.web_mismatch_signal,
            "multi_service_signal": self.multi_service_signal,
            "trust_signal": self.trust_signal,
            "conversion_signal": self.conversion_signal,
            "access_signal": self.access_signal,
            "evidence_quality": self.evidence_quality,
            "reason_for_contact": self.reason_for_contact,
            "personalization_evidence": self.personalization_evidence,
            "outreach_angle": self.outreach_angle,
            "suggested_channel": self.suggested_channel,
            "first_message_type": self.first_message_type,
            "followup_strategy": self.followup_strategy,
            "recommended_offer": self.recommended_offer,
        }
        for key, value in optional_fields.items():
            if value is not None:
                payload[key] = value
        return payload


@dataclass(frozen=True, slots=True)
class MessageDraft:
    channel: str
    body: str
    evidence_ids: tuple[str, ...] = field(default_factory=tuple)
    subject: str | None = None
    preview: str | None = None
    language: str = "es"

    def __post_init__(self) -> None:
        object.__setattr__(self, "channel", normalize_channel(self.channel))
        object.__setattr__(self, "body", _require_text(self.body, "body"))
        evidence_ids = _require_sequence(self.evidence_ids, "evidence_ids")
        object.__setattr__(
            self,
            "evidence_ids",
            tuple(_require_text(item, "evidence_id") for item in evidence_ids),
        )
        object.__setattr__(self, "subject", _require_optional_text(self.subject, "subject"))
        object.__setattr__(self, "preview", _require_optional_text(self.preview, "preview"))
        object.__setattr__(self, "language", _require_text(self.language, "language"))

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "MessageDraft":
        return cls(
            channel=payload["channel"],
            body=payload["body"],
            evidence_ids=payload.get("evidence_ids", ()),
            subject=payload.get("subject"),
            preview=payload.get("preview"),
            language=payload.get("language", "es"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "channel": self.channel,
            "body": self.body,
            "evidence_ids": list(self.evidence_ids),
            "subject": self.subject,
            "preview": self.preview,
            "language": self.language,
        }


@dataclass(frozen=True, slots=True)
class ShadowResult:
    lead_id: str
    state: str
    profile: BanqaProfile
    generated_at: str
    drafts: tuple[MessageDraft, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        profile = self.profile
        if isinstance(profile, Mapping):
            profile = BanqaProfile.from_dict(profile)
        if not isinstance(profile, BanqaProfile):
            raise ValueError("profile must be a BanqaProfile instance or mapping")
        object.__setattr__(self, "profile", profile)
        object.__setattr__(self, "lead_id", _require_text(self.lead_id, "lead_id"))
        object.__setattr__(self, "state", normalize_state(self.state))
        object.__setattr__(self, "generated_at", _require_text(self.generated_at, "generated_at"))
        draft_items = _require_sequence(self.drafts, "drafts")
        object.__setattr__(self, "drafts", tuple(_coerce_draft(item) for item in draft_items))
        if self.lead_id != self.profile.lead_id:
            raise ValueError("lead_id must match profile.lead_id")
        if self.state != self.profile.state:
            raise ValueError("state must match profile.state")

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "ShadowResult":
        return cls(
            lead_id=payload["lead_id"],
            state=payload["state"],
            profile=payload["profile"],
            generated_at=payload["generated_at"],
            drafts=payload.get("drafts", ()),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "lead_id": self.lead_id,
            "state": self.state,
            "profile": self.profile.to_dict(),
            "generated_at": self.generated_at,
            "drafts": [draft.to_dict() for draft in self.drafts],
        }


__all__ = [
    "CANONICAL_CHANNELS",
    "CANONICAL_CRITICAL_BLOCKS",
    "CANONICAL_STATES",
    "BanqaProfile",
    "Evidence",
    "MessageDraft",
    "ShadowResult",
    "normalize_critical_block",
    "normalize_channel",
    "normalize_state",
]
