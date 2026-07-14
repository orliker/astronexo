from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from .models import BanqaProfile, MessageDraft

_PLACEHOLDER_RE = re.compile(r"\[[^\]]+\]|\{\{[^}]+\}\}|<[^>]+>|\b(?:xxx|placeholder)\b", re.I)
_GENERIC_MARKETING = (
    "potencia tu negocio",
    "soluciones innovadoras",
    "lleva tu negocio al siguiente nivel",
    "aumenta tus ventas",
    "ecosistema digital",
    "embudo de conversión",
    "embudo de conversao",
)
_AGGRESSIVE_CTA = (
    "agenda una llamada hoy",
    "reserva una reunión",
    "confirma ahora",
    "contrata ahora",
    "¿cuándo puedes reunirte",
    "quando pode reunir",
)
_PREVIEW_TERMS = ("preview", "previsualización", "pré-visualização", "dirección visual", "direção visual")


def _fold(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text or "")
    return normalized.encode("ascii", "ignore").decode("ascii").lower()


def _fingerprint(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", _fold(text))).strip()


def validate_draft(draft: MessageDraft, profile: BanqaProfile) -> list[str]:
    errors: list[str] = []
    evidence_by_id = {item.evidence_id: item for item in profile.evidence}
    known = [evidence_by_id.get(item) for item in draft.evidence_ids]

    if not draft.evidence_ids or any(item is None for item in known):
        errors.append("unknown_evidence_id")
    supported_claims = [item.safe_claim for item in known if item is not None]
    if not supported_claims or not any(claim in draft.body for claim in supported_claims):
        errors.append("missing_safe_claim")
    if _PLACEHOLDER_RE.search(draft.body) or (draft.subject and _PLACEHOLDER_RE.search(draft.subject)):
        errors.append("placeholder")
    folded = _fold(f"{draft.subject or ''} {draft.body}")
    if any(_fold(phrase) in folded for phrase in _GENERIC_MARKETING):
        errors.append("generic_marketing_language")
    if any(_fold(phrase) in folded for phrase in _AGGRESSIVE_CTA):
        errors.append("aggressive_cta")
    mentions_preview = draft.preview is not None or any(
        _fold(term) in folded for term in _PREVIEW_TERMS
    )
    if mentions_preview and not profile.preview_recommended:
        errors.append("preview_not_allowed")
    if draft.channel == "whatsapp":
        if len(draft.body) > 300:
            errors.append("whatsapp_too_long")
        if len(draft.body.splitlines()) > 4:
            errors.append("whatsapp_too_many_lines")
        if draft.body.count("?") + draft.body.count("¿") > 2:
            errors.append("whatsapp_multiple_questions")
    if draft.channel == "instagram" and not 180 <= len(draft.body) <= 320:
        errors.append("instagram_length")
    if draft.channel == "email":
        word_count = len(re.findall(r"\b[\wÁÉÍÓÚÜÑáéíóúüñÃÕÇãõçÀÂÊÔàâêô-]+\b", draft.body))
        if not 70 <= word_count <= 120:
            errors.append("email_word_count")
        if not draft.subject or not 3 <= len(draft.subject.split()) <= 6:
            errors.append("email_subject_length")
    return list(dict.fromkeys(errors))


def validate_batch(
    drafts: Iterable[MessageDraft],
    profile: BanqaProfile,
) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    seen: dict[str, str] = {}
    for draft in drafts:
        errors = validate_draft(draft, profile)
        fingerprint = _fingerprint(draft.body)
        if fingerprint in seen:
            errors.append("duplicate_channel_copy")
        else:
            seen[fingerprint] = draft.channel
        result[draft.channel] = list(dict.fromkeys(errors))
    return result


__all__ = ["validate_batch", "validate_draft"]
