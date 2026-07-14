"""Optional AI polish layer for BANQA Method deterministic drafts.

This module is a *strictly optional* enhancement on top of the deterministic
generators in :mod:`messaging`. Given a :class:`MessageDraft` that was already
built from real, traceable evidence, :func:`pulir` asks an LLM (via the existing
``cerebro_ia`` brain in SISTEMA_CIERRE) to rewrite the body so it reads more
human/natural -- **using only the same evidence** that the deterministic draft
already contains.

Hard guarantees (the whole point of this layer):

- The deterministic draft is the source of truth. If the AI is unavailable,
  errors out, or returns something that fails validation, :func:`pulir` returns
  the original draft **untouched** (pure fallback, never raises).
- The AI may NOT introduce new facts: the prompt forbids inventing data,
  placeholders and prices, and the validator rejects any output that drops the
  evidence ``safe_claim`` or the no-pressure soft close.

No API keys are read, logged or printed here; all credential handling lives
inside ``cerebro_ia``.
"""
from __future__ import annotations

import os
import sys
from dataclasses import replace
from pathlib import Path
from typing import Callable, Optional

from .models import BanqaProfile, Evidence, MessageDraft

# Engine signature: (system_prompt, user_prompt) -> polished_text | None
Engine = Callable[[str, str], Optional[str]]

# Soft, no-pressure closing phrase that MUST survive polishing, per language.
_SOFT_CLOSE = {
    "es": "no pasa nada",
    "pt-pt": "sem problema",
    "en": "no worries",
}

# Banned tokens (placeholders / AI tells). Prices are handled separately.
_BANNED_SUBSTRINGS = (
    "[name]",
    "[nombre]",
    "{company}",
    "{empresa}",
    "xxx",
    "chatgpt",
    "language model",
    "inteligencia artificial",
    "soy una ia",
    "sou uma ia",
    "i am an ai",
    "as an ai",
)

# Currency / price tells that must never appear in a polished body.
_PRICE_TOKENS = ("€", "$", "£", "eur", "usd", "precio", "preço", "price", "cost", "coste")


def _sistema_cierre_dir() -> Path:
    """Locate the SISTEMA_CIERRE directory that hosts ``cerebro_ia``.

    BANQA_METHOD_V6 lives inside SISTEMA_CIERRE, so it is this file's
    great-grandparent (messaging_ai.py -> banqa_method -> BANQA_METHOD_V6 ->
    SISTEMA_CIERRE).
    """
    return Path(__file__).resolve().parents[2]


def _default_engine() -> Optional[Engine]:
    """Build an engine backed by ``cerebro_ia`` if it can be imported.

    Returns ``None`` (not an exception) when the brain is unavailable, so the
    caller cleanly falls back to the deterministic draft.
    """
    sistema_dir = _sistema_cierre_dir()
    sistema_str = str(sistema_dir)
    added_path = False
    try:
        if sistema_str not in sys.path:
            sys.path.insert(0, sistema_str)
            added_path = True
        import cerebro_ia  # type: ignore
    except Exception:
        if added_path:
            try:
                sys.path.remove(sistema_str)
            except ValueError:
                pass
        return None

    generar = getattr(cerebro_ia, "_generar", None)
    if not callable(generar):
        return None

    def _engine(system: str, user: str) -> Optional[str]:
        try:
            result = generar(system, user)
        except Exception:
            return None
        # cerebro_ia._generar returns (text, motor); be tolerant of a bare str.
        if isinstance(result, tuple):
            return result[0]
        return result

    return _engine


def _evidence_for_draft(draft: MessageDraft, profile: BanqaProfile) -> tuple[Evidence, ...]:
    by_id = {item.evidence_id: item for item in profile.evidence}
    return tuple(by_id[eid] for eid in draft.evidence_ids if eid in by_id)


def _build_prompt(
    draft: MessageDraft,
    profile: BanqaProfile,
    lang: str,
    evidences: tuple[Evidence, ...],
) -> tuple[str, str]:
    soft_close = _SOFT_CLOSE.get(lang, _SOFT_CLOSE["es"])
    claims = "\n".join(f"- {ev.safe_claim}" for ev in evidences)

    system = (
        "You rewrite an outreach message so it sounds MORE human and natural, "
        "while staying 100% faithful to the facts already in it. "
        "STRICT RULES (breaking any one invalidates the output):\n"
        "1. Use ONLY the evidence claims provided. Do NOT invent any new fact, "
        "number, date, award, location or detail.\n"
        "2. Keep each evidence claim present, word for word, somewhere in the body.\n"
        "3. No placeholders (no [name], {company}, XXX). No prices, money amounts "
        "or currency. Never mention being an AI.\n"
        f"4. Keep the same language: {lang}. Keep the no-pressure closing intact "
        f"(it must still contain '{soft_close}').\n"
        "5. Keep roughly the same length and structure. Return ONLY the rewritten "
        "body, no quotes, no preamble, no subject."
    )
    user = (
        f"Channel: {draft.channel}\n"
        f"Language: {lang}\n"
        f"Company: {profile.company_name}\n"
        "Evidence claims you must keep verbatim:\n"
        f"{claims}\n\n"
        "Original message body to rewrite more naturally:\n"
        f"{draft.body}"
    )
    return system, user


def _is_valid_polish(
    text: str,
    draft: MessageDraft,
    lang: str,
    evidences: tuple[Evidence, ...],
) -> bool:
    if not isinstance(text, str):
        return False
    polished = text.strip()
    if not polished:
        return False

    # Sane length: within a reasonable band around the deterministic draft.
    original_len = len(draft.body)
    if not (original_len * 0.5 <= len(polished) <= original_len * 1.8 + 60):
        return False

    lowered = polished.lower()

    for banned in _BANNED_SUBSTRINGS:
        if banned in lowered:
            return False
    for token in _PRICE_TOKENS:
        if token in lowered:
            return False

    # Soft close must survive.
    soft_close = _SOFT_CLOSE.get(lang, _SOFT_CLOSE["es"])
    if soft_close.lower() not in lowered:
        return False

    # Every evidence safe_claim must remain verbatim -> no fact drift.
    if not evidences:
        return False
    for ev in evidences:
        if ev.safe_claim not in polished:
            return False

    return True


def pulir(
    draft: MessageDraft,
    profile: BanqaProfile,
    lang: str = "es",
    *,
    engine: Optional[Engine] = None,
) -> MessageDraft:
    """Return an AI-polished copy of ``draft`` or the original draft as fallback.

    Args:
        draft: The deterministic :class:`MessageDraft` to humanise.
        profile: The source profile (provides the evidence ground truth).
        lang: Language code ('es', 'pt-pt' or 'en'); defaults to the draft's own.
        engine: Optional injectable callable ``(system, user) -> text | None``.
            Mainly for tests; when omitted, the ``cerebro_ia`` brain is used if
            available. Never raises -- any failure yields the original draft.

    The returned draft preserves ``channel``, ``subject``, ``evidence_ids``,
    ``preview`` and ``language``; only ``body`` may change, and only if the
    polished text passes every safety check.
    """
    if not isinstance(draft, MessageDraft):
        raise ValueError("draft must be a MessageDraft instance")
    if not isinstance(profile, BanqaProfile):
        raise ValueError("profile must be a BanqaProfile instance")

    language = (lang or draft.language or "es").strip().lower()
    if language not in _SOFT_CLOSE:
        # Unknown language -> nothing safe to polish; keep deterministic draft.
        return draft

    evidences = _evidence_for_draft(draft, profile)
    if not evidences:
        return draft

    active_engine = engine if engine is not None else _default_engine()
    if active_engine is None:
        return draft

    system, user = _build_prompt(draft, profile, language, evidences)
    try:
        polished = active_engine(system, user)
    except Exception:
        return draft

    if not _is_valid_polish(polished or "", draft, language, evidences):
        return draft

    try:
        return replace(draft, body=polished.strip())
    except Exception:
        return draft


__all__ = ["pulir", "Engine"]
