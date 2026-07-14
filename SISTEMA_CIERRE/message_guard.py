# -*- coding: utf-8 -*-
"""Deterministic quality gate for first-contact outreach messages."""

from __future__ import annotations

import hashlib
import re
import unicodedata

from commercial_diagnosis import NO_RESERVATION_HINTS


SPANISH_MARKERS = {
    "hola",
    "vosotros",
    "vuestra",
    "vuestro",
    "teneis",
    "gustaria",
    "enseno",
    "ensenaros",
}
PORTUGUESE_MARKERS = {
    "ola",
    "voces",
    "vosso",
    "vossa",
    "nao",
    "telemovel",
    "gostaria",
    "mostrarvos",
}
NO_WEB_PATTERNS = (
    r"\bno\s+(?:teneis|tienen|tiene)\s+(?:una\s+)?(?:web|pagina web)\b",
    r"\bsin\s+(?:una\s+)?(?:web|pagina web)\b",
    r"\bno\s+hay\s+(?:una\s+)?web\b",
    r"\bnao\s+tem\s+(?:um\s+)?site\b",
    r"\bsem\s+(?:um\s+)?site\b",
    r"\bsi\s+(?:tuvierais|tuvieran|tuvieras|tuvieseis|contarais|contaran|contases)\s+"
    r"(?:con\s+)?(?:una\s+)?(?:web|pagina web)\b",
    r"\bse\s+(?:tivessem|tivesse|tivesses)\s+(?:um\s+)?site\b",
    r"\bno\s+encontre\s+(?:facilmente\s+)?(?:vuestra|tu|su)?\s*(?:web|pagina web)\b",
    r"\bnao\s+encontrei\s+(?:facilmente\s+)?(?:o\s+)?(?:vosso|seu)?\s*site\b",
)
GENERIC_WEB_PREVIEW_PATTERNS = (
    r"\bejemplo\s+(?:visual\s+)?(?:de\s+)?(?:una\s+)?(?:pagina\s+)?web\b",
    r"\bcomo\s+quedaria\s+(?:vuestra|tu|su)?\s*(?:pagina\s+)?web\b",
    r"\bpreview\s+(?:de\s+)?(?:una\s+)?(?:pagina\s+)?web\b",
)
QUESTION_LANGUAGE_MARKERS = (
    "me pregunte",
    "me preguntaba",
    "si os ayudaria",
    "si te ayudaria",
    "si podria",
    "podria",
    "quizas",
    "tal vez",
)
SERVICE_CATEGORY_KEYWORDS = {
    "web": ("web", "landing", "pagina"),
    "seo_local": ("seo", "ficha local", "ficha google", "google", "busqueda local"),
    "ecommerce": ("tienda online", "checkout", "ecommerce", "catalogo"),
    "social_auto": ("instagram", "whatsapp", "dm"),
    "call_auto": ("llamadas", "telefono", "agenda"),
    "prospecting": ("prospeccion", "apollo", "leads"),
    "app": ("portal", "app", "aplicacion"),
}
SERVICE_KEY_CATEGORIES = {
    "web_conversion": {"web"},
    "seo_local": {"seo_local"},
    "captacion_local": {"web", "seo_local"},
    "ecommerce_recovery": {"ecommerce"},
    "whatsapp_instagram": {"social_auto"},
    "call_automation": {"call_auto"},
    "bot_prospeccion": {"prospecting"},
    "business_app": {"app"},
}


def normalize_message(text: str) -> str:
    lines = []
    for raw in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = re.sub(r"[ \t]+", " ", raw).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def validate_message(text: str, lead: dict) -> list[str]:
    text = normalize_message(text)
    text_ascii = _normalize_ascii(text)
    errors: list[str] = []
    nonempty_lines = text.splitlines()

    if re.search(r"Ãƒ|Ã‚|Â[¿¡ªº]|â€|ï¿½|�", text):
        errors.append("codificacion_corrupta")

    if len(text) < 40:
        errors.append("demasiado_corto")
    if len(text) > 360:
        errors.append("demasiado_largo")
    if len(nonempty_lines) > 4:
        errors.append("demasiadas_lineas")
    if not re.search(r"[.!?…]$", text):
        errors.append("truncado")
    if re.search(r"\b(y|o|pero|porque|para|con|de|que|e|ou|mas|por|com)\s*$", text_ascii):
        if "truncado" not in errors:
            errors.append("truncado")
    if "?" not in text and "¿" not in text:
        errors.append("sin_pregunta_final")
    if re.search(r"\bmini\s+mapa\b", text_ascii):
        errors.append("preview_generica_repetida")
    if re.search(
        r"\b(?:horario|opening hours|horas de abertura|ficha publica|aberto ao domingo)\b",
        text_ascii,
    ):
        errors.append("horario_como_gancho")
    if re.search(
        r"\b(?:creamos automatizacion|criamos automacao|una pregunta|idea breve aplicada|ideia breve aplicada)\b",
        text_ascii,
    ):
        errors.append("plantilla_historica")
    # Muletillas genéricas que delatan plantilla/bot (feedback del usuario 2026-07-13).
    if re.search(
        r"(?:puede estar dejando escapar|puede estar perdiendo|podria estar perdiendo"
        r"|deja(?:ndo)? escapar oportunidades|may be losing out|might be missing out"
        r"|pode estar a perder|se (?:os |te )?escap\w* (?:clientes?|ventas?|citas?|reservas?)"
        r"|os hace perder clientes|no se (?:os |te )?escape ninguna"
        r"|se (?:os |te )?escape algun\w*|parte de ese interes se pierde"
        r"|pode estar a custar-vos|isso pode estar a custar)",
        text_ascii,
    ):
        errors.append("muletilla_generica")
    if re.search(
        r"\b(?:hemos|he|te|os) (?:preparado|montado)\b|\bja (?:preparei|montamos)\b",
        text_ascii,
    ):
        errors.append("preview_fingida")
    if re.search(r"\b(?:un lio|tiempo brutal)\b", text_ascii):
        errors.append("tono_artificial")
    # Un primer contacto humano no pega URLs: eso grita bot y ensucia el mensaje.
    if re.search(r"https?://|www\.[a-z0-9-]+\.[a-z]{2,}", text_ascii):
        errors.append("url_en_mensaje")
    # Recitar la evidencia cruda del scraper ("horario 11-12, no reservas, barra walk")
    # delata al bot: dos o más fragmentos técnicos seguidos separados por comas.
    if re.search(
        r"(?:horario|opening)[^.\n]{0,40},[^.\n]{0,40}\b(?:walk|non-stop|nonstop|no reservas|sin reservas)\b",
        text_ascii,
    ):
        errors.append("evidencia_cruda_pegada")
    if re.search(r"\[[^\]]+\]|<[^>]+>|XXX|POR_DEFINIR|PLACEHOLDER", text, re.I):
        errors.append("placeholder")

    language = str(lead.get("idioma") or "").lower()
    tokens = set(re.findall(r"[a-záéíóúüñãõçêôà]+", text.lower()))
    tokens_ascii = {_normalize_ascii(token) for token in tokens}
    if language.startswith(("esp", "spa")) and tokens_ascii & PORTUGUESE_MARKERS:
        errors.append("idioma_mezclado")
    if language.startswith(("port", "pt")) and tokens_ascii & SPANISH_MARKERS:
        errors.append("idioma_mezclado")

    status = str(lead.get("web_status") or "unknown").lower()
    if status in {"unknown", "good", "excellent"} and claims_no_web(text):
        errors.append("afirmacion_web_insegura")
    if status == "broken" and claims_no_web(text):
        errors.append("afirmacion_web_incoherente")
    if status in {"good", "excellent", "needs_refresh"} and claims_generic_web_preview(text):
        errors.append("oferta_web_generica_incoherente")

    evidence = set(lead.get("evidence") or [])
    operational_evidence = evidence.intersection(
        {"seguimiento_manual", "citas_manual", "sin_flujo_whatsapp", "reserva_por_dm"}
    )
    if not operational_evidence and re.search(
        r"\b(?:responder|gestion\w*) (?:todo )?a mano\b|\bse (?:os |te )?acumulan\b",
        text_ascii,
    ):
        errors.append("operacion_manual_no_verificada")
    if not {"instagram_activo", "facebook_activo"}.intersection(evidence) and re.search(
        r"\b(?:mucho movimiento|mucha actividad|moveis mucho)\b.{0,45}\b(?:instagram|facebook|whatsapp)\b",
        text_ascii,
    ):
        errors.append("actividad_social_no_verificada")
    if evidence == {"sin_reserva_online_visible"} or (
        "sin_reserva_online_visible" in evidence
        and not evidence.intersection({"citas_manual", "reserva_por_dm", "sin_flujo_whatsapp"})
    ):
        manual_claim = re.search(
            r"\b(?:gestion\w*|ger\w*)\s+(?:de\s+)?(?:forma\s+)?manual",
            text_ascii,
        )
        conditional_manual = re.search(r"\b(?:si|se)\b.{0,120}\bmanual", text_ascii)
        if manual_claim and not conditional_manual:
            errors.append("operacion_manual_no_verificada")

    if re.search(r"\b(garantiz|seguro que|duplicara|triplicara|100%)\b", text_ascii):
        errors.append("promesa_no_demostrada")

    # COHERENCIA RESERVAS: si el negocio NO acepta reservas (walk-in), ofrecer
    # gestión/automatización de reservas o citas quema el lead (caso Cantina Machito).
    free_text = " ".join(
        str(lead.get(key) or "") for key in ("profile_clue", "descripcion", "bio", "notas")
    ).lower() + " " + " ".join(str(item or "") for item in (lead.get("evidence") or [])).lower()
    no_reservas = any(hint in free_text for hint in NO_RESERVATION_HINTS)
    if no_reservas and re.search(
        r"\b(?:reserv\w+|citas?|agendar?|agenda|bookings?|marcac\w+)\b", text_ascii
    ):
        errors.append("oferta_reservas_a_negocio_walk_in")

    return list(dict.fromkeys(errors))


def validate_evidence_message(message: str, diagnosis: dict) -> list[str]:
    text = _normalize_ascii(normalize_message(message))
    observed = [
        _normalize_ascii(item)
        for item in diagnosis.get("observed_evidence", [])
        if str(item or "").strip()
    ]
    allowed_claims = _allowed_claim_types(observed)
    mentioned_claims = _message_claim_types(text)
    mentioned_categories = _message_categories(text)
    expected_categories = set(SERVICE_KEY_CATEGORIES.get(str(diagnosis.get("service_key") or ""), set()))
    if not expected_categories:
        expected_categories = _message_categories(_normalize_ascii(diagnosis.get("service_label") or ""))

    errors: list[str] = []
    if "broken_web" in mentioned_claims and "broken_web" not in allowed_claims:
        errors.append("claim_sin_evidencia")
    if "missing_web" in mentioned_claims and "missing_web" not in allowed_claims:
        errors.append("claim_sin_evidencia")

    unexpected_categories = mentioned_categories - expected_categories
    if unexpected_categories:
        if "claim_sin_evidencia" not in errors:
            errors.append("claim_sin_evidencia")
        errors.append("servicio_incoherente")

    if str(diagnosis.get("claim_mode") or "") == "question" and not _uses_question_language(text):
        errors.append("claim_mode_incorrecto")

    return list(dict.fromkeys(errors))


def claims_no_web(text: str) -> bool:
    normalized = _normalize_for_match(text)
    if any(re.search(pattern, normalized) for pattern in NO_WEB_PATTERNS):
        return True
    return (
        "sin web" in normalized
        or "no hay web" in normalized
        or re.search(r"\bno\s+ten\w*\s+web\b", normalized) is not None
        or "nao tem site" in normalized
        or "sem site" in normalized
    )


def claims_generic_web_preview(text: str) -> bool:
    normalized = _normalize_ascii(text)
    return any(re.search(pattern, normalized) for pattern in GENERIC_WEB_PREVIEW_PATTERNS)


def message_fingerprint(text: str, business_name: str = "") -> str:
    clean = _normalize_for_match(normalize_message(text))
    if business_name:
        business = _normalize_for_match(business_name)
        if business:
            clean = re.sub(rf"\b{re.escape(business)}\b", " negocio ", clean)
            for token in sorted({token for token in business.split() if len(token) > 2}, key=len, reverse=True):
                clean = re.sub(rf"\b{re.escape(token)}\b", " negocio ", clean)
    clean = re.sub(r"\b(restaurante|hotel|clinica|negocio)\b", " negocio ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:16]


def _allowed_claim_types(observed: list[str]) -> set[str]:
    claims: set[str] = set()
    for item in observed:
        if "no cargo" in item or "caida" in item or "error" in item:
            claims.add("broken_web")
        if "sin web" in item or "no se encontro una web oficial" in item:
            claims.add("missing_web")
    return claims


def _message_claim_types(text: str) -> set[str]:
    text = _normalize_for_match(text)
    claims: set[str] = set()
    if re.search(r"\b(?:web|pagina)\b.*\b(?:no carga|caida|da error|cayo)\b", text):
        claims.add("broken_web")
    if (
        "sin web" in text
        or re.search(r"\bno\s+ten\w*\s+web\b", text) is not None
        or "nao tem site" in text
        or "sem site" in text
        or re.search(
            r"\bno\s+encontr\w*\b.*\b(?:vuestra|tu|su|propia|propio)\b.*\b(?:web|pagina)\b",
            text,
        )
        is not None
        or re.search(
            r"\bnao\s+encontr\w*\b.*\b(?:vosso|sua|seu|propria|proprio)\b.*\bsite\b",
            text,
        )
        is not None
    ):
        claims.add("missing_web")
    return claims


def _message_categories(text: str) -> set[str]:
    categories: set[str] = set()
    for category, keywords in SERVICE_CATEGORY_KEYWORDS.items():
        if any(re.search(r"\b" + re.escape(_normalize_ascii(keyword)) + r"\b", text) for keyword in keywords):
            categories.add(category)
    return categories


def _uses_question_language(text: str) -> bool:
    normalized = _normalize_ascii(text)
    return "?" in text and any(marker in normalized for marker in QUESTION_LANGUAGE_MARKERS)


def _normalize_ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()


def _normalize_for_match(text: str) -> str:
    # Remove the common inverted-question-mark mojibake prefix before ASCII
    # folding; otherwise "Â¿Te" becomes "aTe" and changes fingerprints.
    normalized = _normalize_ascii(str(text or "").replace("Â", ""))
    normalized = re.sub(r"[^a-z0-9\s]+", "", normalized)
    return re.sub(r"\s+", " ", normalized).strip()
