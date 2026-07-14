# -*- coding: utf-8 -*-
"""Premium outreach message strategy and simulation helpers."""

from __future__ import annotations

import json
import re
from pathlib import Path
from datetime import date

import ai_team
import fallback_copy
import message_guard
from service_intelligence import diagnose_offer


CHANNEL_LIMITS = {"whatsapp": 360, "instagram": 650, "email": 1600}
LOG_FILE = Path(__file__).resolve().parent / "data" / "ai_team_errors.log"


OUTPUT_LANGUAGE_NAMES = {
    "english": "inglés natural (británico)",
    "espanol": "español de España",
    "portugues": "portugués europeo",
}


def output_language(lead: dict) -> str:
    raw = str(lead.get("idioma") or "").strip().lower()
    for prefix, name in (("port", "portugues"), ("esp", "espanol"), ("span", "espanol"), ("eng", "english")):
        if raw.startswith(prefix):
            return name
    return "english"


def lead_brief(lead: dict, channel: str) -> dict:
    plan = diagnose_offer(lead)
    language_key = output_language(lead)
    language_name = OUTPUT_LANGUAGE_NAMES[language_key]
    brief = {
        "channel": channel,
        "business": lead.get("nombre"),
        "city": lead.get("ciudad") or lead.get("ubicacion"),
        "country": lead.get("country") or lead.get("pais"),
        "language": lead.get("idioma"),
        "niche": lead.get("nicho") or lead.get("sector"),
        "web_status": lead.get("web_status") or lead.get("web_estado") or "unknown",
        "instagram": lead.get("instagram"),
        "evidence": (lead.get("evidence") or [])[:8],
        "service": plan,
        "estrategia": [
            "Este es un mensaje de CURAR EL SANGRADO: el negocio tiene una herida "
            "concreta que le cuesta dinero o tiempo cada semana, y nosotros la vimos.",
            "1) Abre con LO QUE VISTE de ese negocio en concreto (su actividad, su "
            "situación digital), dicho como lo diría una persona que de verdad miró.",
            "2) Nombra el sangrado: la consecuencia económica específica de esa "
            "carencia EN SU SECTOR (ticket medio, mesas, citas, pedidos, pacientes...).",
            "3) Ofrece la solución EXACTA del campo service (no otra) y propón "
            "ENSEÑARLA hecha para ellos: una demo/preview ya preparada con su caso, "
            "para que vean que somos serios antes de pagar nada.",
            "4) Cierra con UNA pregunta fácil de responder con un sí.",
        ],
        "rules": [
            f"IDIOMA OBLIGATORIO: escribe TODO el texto (asunto incluido) en {language_name}. "
            "Ni una sola palabra, saludo o signo (¿¡) de otro idioma.",
            "PROHIBIDO incluir URLs, enlaces o dominios en el mensaje (grita bot).",
            "PROHIBIDO recitar datos crudos del perfil o del scraper (nada de "
            "'horario 11-12, no reservas, barra walk'): traduce lo observado a UNA "
            "frase natural de persona que visitó el sitio.",
            "PROHIBIDAS las muletillas de plantilla: 'puede estar dejando escapar', "
            "'puede estar perdiendo oportunidades', 'hemos notado que', "
            "'convertir visitas en...'. Suenan a bot masivo.",
            "Si la evidencia dice que el negocio NO acepta reservas (walk-in), "
            "PROHIBIDO mencionar reservas, citas o agenda: el ángulo es carta QR, "
            "pedidos, ticket medio o reseñas.",
            "VARÍA la estructura: no empieces siempre con 'Hola, soy...'. Puedes abrir "
            "con la observación o una pregunta concreta y presentarte después "
            "(en WhatsApp identifícate en algún punto como Alex de AstroNexo Studio).",
            "No inventes datos: si la evidencia es incierta, habla como hipótesis.",
            "No uses precios, descuentos ni urgencia falsa.",
            "Una sola pregunta final clara.",
            "Nunca uses el horario, que abra en fin de semana o la ficha pública como argumento de venta.",
            "Si no hay una carencia verificable, no afirmes que existe: plantea una mejora específica como hipótesis.",
            "No uses la expresión mini mapa ni un recurso genérico repetible entre negocios.",
            "La preview debe ser un entregable concreto adaptado a la actividad de ESTE negocio.",
            "Si la única evidencia es sin_reserva_online_visible, solo di que no viste una reserva online visible; no afirmes que gestionan manualmente, por WhatsApp o por Instagram.",
            "El texto NO debe servir para otro negocio cambiando solo el nombre: usa la actividad y el detalle observado.",
        ],
    }
    profile_clue = str(lead.get("profile_clue") or "").strip()
    if profile_clue:
        brief["observado_en_perfil"] = profile_clue[:220]
    return brief


def _system(channel: str, lead: dict | None = None) -> str:
    language_name = OUTPUT_LANGUAGE_NAMES[output_language(lead or {})]
    base = (
        "Eres Alex, fundador de AstroNexo Studio, y escribes tú mismo un primer contacto "
        f"por {channel} a un negocio que investigaste de verdad. NO eres un bot de "
        "plantillas: cada mensaje nace de lo observado en ESE negocio y de la herida "
        "económica concreta que le está sangrando. Tu intención real es AYUDAR: viste un "
        "problema que le cuesta dinero, sabes arreglarlo, y quieres enseñárselo resuelto "
        "(demo/preview gratis) antes de hablar de nada más. Suenas humano, directo y "
        "respetuoso; jamás exageras ni prometes resultados. "
    )
    if channel == "whatsapp":
        base += (
            "CONTEXTO CRÍTICO DE WHATSAPP: le escribes desde un número que no conoce, "
            "así que cada palabra debe generar confianza, no venderle nada todavía. "
            "Escribe como una persona real tecleando en su móvil: frases cortas, lenguaje "
            "de la calle (sin palabras de agencia como 'conversión', 'optimizar', "
            "'potenciar', 'oportunidades comerciales'), máximo 3-4 frases en total. "
            "Nada de estructuras perfectas de vendedor; sí la naturalidad de alguien que "
            "vio algo y le nació escribir. Preséntate con una línea simple (quién eres y "
            "a qué te dedicas, sin título rimbombante). El objetivo del mensaje es UNA "
            "cosa: que le pique la curiosidad de ver lo que ya le preparaste. "
        )
    return base + (
        f"REGLA INQUEBRANTABLE: el texto que entregas va dirigido al negocio y debe estar "
        f"escrito ÍNTEGRAMENTE en {language_name}; estas instrucciones están en español, "
        "pero tu salida jamás mezcla idiomas."
    )


def _prompt(lead: dict, channel: str) -> str:
    brief = lead_brief(lead, channel)
    language_name = OUTPUT_LANGUAGE_NAMES[output_language(lead)]
    if channel == "email":
        output = (
            "Devuelve SOLO JSON válido con keys subject y body. "
            "body debe tener 3-5 párrafos cortos."
        )
    else:
        output = "Devuelve SOLO el mensaje, sin etiquetas ni explicación."
    hard_limit = CHANNEL_LIMITS[channel]
    target = int(hard_limit * 0.8)
    return (
        f"Brief JSON:\n{json.dumps(brief, ensure_ascii=False, indent=2)}\n\n"
        f"IDIOMA DEL MENSAJE (obligatorio, sin excepciones): {language_name}.\n"
        f"LONGITUD ESTRICTA: máximo {target} caracteres en total. Cualquier mensaje "
        f"que supere {hard_limit} caracteres se descarta automáticamente, así que sé breve.\n"
        "Estructura: saludo breve, observación concreta, herida comercial, "
        "preview gratis, pregunta final.\n"
        f"{output}"
    )


def generate_with_gemini(lead: dict, channel: str) -> dict:
    result = ai_team.gemini_generate(
        _prompt(lead, channel),
        system=_system(channel, lead),
        # Gemini 2.5 puede consumir parte del presupuesto en razonamiento interno.
        # Dejamos margen suficiente y aplicamos el limite visible despues.
        max_output_tokens=1800 if channel == "email" else 1400,
        response_mime_type="application/json" if channel == "email" else "",
    )
    if not result.ok:
        if fallback_copy.is_quota_exhaustion(result.error):
            fallback = _validated_fallback(lead, channel)
            if fallback.get("ok"):
                return fallback
        _log_ai_error(channel, result.error)
        return {
            "ok": False,
            "provider": result.provider,
            "model": result.model,
            "error": result.error,
        }
    if channel == "email":
        parsed = _parse_email_json(result.text)
        if not parsed:
            _log_ai_error(channel, "invalid_email_json:" + result.text[:220].replace("\n", " "))
            return _validated_fallback(lead, channel, "invalid_email_json")
        subject, body = parsed
        body = _clean_email_body(body)
        if len(body) < 180:
            _log_ai_error(channel, "email_too_short:" + body[:160].replace("\n", " "))
            return _validated_fallback(lead, channel, "email_too_short")
        copy_errors = validate_email_copy(subject, body, lead)
        if copy_errors:
            error = ",".join(copy_errors)
            _log_ai_error(channel, error)
            return _validated_fallback(lead, channel, error)
        return {
            "ok": True,
            "subject": subject.strip()[:110],
            "body": body,
            "provider": "gemini",
            "model": result.model,
        }
    text = message_guard.normalize_message(result.text)
    errors = message_guard.validate_message(text, lead)
    if channel == "instagram":
        errors = [
            error for error in errors
            if error not in {"demasiado_largo", "demasiadas_lineas"}
        ]
    if len(text) > CHANNEL_LIMITS[channel]:
        errors.append("demasiado_largo")
    if errors:
        _log_ai_error(channel, ",".join(errors))
        return _validated_fallback(lead, channel, ",".join(errors))
    return {
        "ok": True,
        "text": text,
        "provider": "gemini",
        "model": result.model,
        "fingerprint": message_guard.message_fingerprint(text, lead.get("nombre", "")),
    }


def engine_label(result: dict) -> str:
    return str(result.get("engine") or f"{result.get('provider', 'gemini')}:{result.get('model', 'unknown')}")


def approved_engine(value: object) -> bool:
    engine = str(value or "").lower()
    return engine.startswith(("gemini:", "fallback:composed-"))


def _validated_fallback(lead: dict, channel: str, trigger: str = "quota") -> dict:
    fallback = fallback_copy.generate(lead, channel)
    if not fallback.get("ok"):
        return fallback
    if channel == "email":
        errors = validate_email_copy(fallback["subject"], fallback["body"], lead)
    else:
        errors = message_guard.validate_message(fallback["text"], lead)
        if channel == "instagram":
            errors = [
                error for error in errors
                if error not in {"demasiado_largo", "demasiadas_lineas"}
            ]
        if len(fallback["text"]) > CHANNEL_LIMITS[channel]:
            errors.append("demasiado_largo")
    if errors:
        error = "fallback_rejected:" + ",".join(errors)
        _log_ai_error(channel, error)
        return {"ok": False, "provider": "fallback", "model": "composed-v1", "error": error}
    fallback["fallback_trigger"] = trigger
    return fallback


def _parse_email_json(text: str) -> tuple[str, str] | None:
    clean = str(text or "").strip()
    clean = re.sub(r"^\s*```(?:json)?\s*", "", clean, flags=re.I).strip()
    clean = re.sub(r"\s*```\s*$", "", clean).strip()
    try:
        data = json.loads(clean)
    except Exception:
        match = re.search(r"\{.*\}", clean, flags=re.S)
        if not match:
            return _parse_email_loose(clean)
        try:
            data = json.loads(match.group(0))
        except Exception:
            return _parse_email_loose(clean)
    subject = str(data.get("subject") or data.get("asunto") or "").strip()
    body = str(data.get("body") or data.get("cuerpo") or "").strip()
    if len(subject) < 4 or len(body) < 80:
        return None
    return subject, body


def _parse_email_loose(text: str) -> tuple[str, str] | None:
    subject_match = re.search(r'"?(?:subject|asunto)"?\s*:\s*"([^"]{4,140})"', text, flags=re.I | re.S)
    body_match = re.search(r'"?(?:body|cuerpo)"?\s*:\s*"', text, flags=re.I)
    if not subject_match or not body_match:
        return None
    subject = subject_match.group(1).replace("\\n", " ").strip()
    body = text[body_match.end():]
    body = re.sub(r"\s*```\s*$", "", body).strip()
    body = re.sub(r'"\s*[,}]?\s*$', "", body, flags=re.S).strip()
    body = body.replace("\\\n", "\n").replace("\\n", "\n").replace('\\"', '"').strip()
    if len(subject) < 4 or len(body) < 80:
        return None
    return subject, body


def score_message(message: str, lead: dict, channel: str = "whatsapp") -> dict:
    text = message_guard.normalize_message(message)
    normalized = _ascii(text)
    plan = diagnose_offer(lead)
    errors = _validate_for_score(text, lead, channel)
    score = 50
    reasons: list[str] = []
    if errors:
        score -= 14 * len(set(errors))
        reasons.append("errores_guard:" + ",".join(sorted(set(errors))))
    if lead.get("nombre") and _ascii(lead["nombre"]).split()[0] in normalized:
        score += 7
        reasons.append("nombra_negocio")
    if any(_ascii(e).split(":")[0] in normalized for e in plan.get("observed_evidence", [])):
        score += 8
        reasons.append("usa_evidencia")
    if any(word in normalized for word in ("perder", "pierde", "coste", "tempo", "tiempo", "ventas", "reservas", "pedidos", "clientes")):
        score += 12
        reasons.append("dolor_economico")
    if any(word in normalized for word in ("preview", "previa", "pre-visualizacao", "ejemplo", "exemplo", "nota corta", "nota breve")):
        score += 12
        reasons.append("valor_preview")
    if "?" in text:
        score += 6
        reasons.append("cta_pregunta")
    length = len(text)
    ideal = (90, 340) if channel == "whatsapp" else ((120, 650) if channel == "instagram" else (350, 1400))
    if ideal[0] <= length <= ideal[1]:
        score += 8
        reasons.append("longitud_ok")
    else:
        score -= 8
        reasons.append("longitud_fuera")
    if re.search(r"\b(barato|muy accesible|descuento|garantiz|100%)\b", normalized):
        score -= 15
        reasons.append("riesgo_promesa_precio")
    if _looks_mixed_language(normalized):
        score -= 20
        errors.append("mezcla_idioma")
        reasons.append("mezcla_idioma")
    return {"score": max(0, min(100, score)), "reasons": reasons, "errors": errors}


def simulate_customer_reply(message: str, lead: dict, channel: str = "whatsapp") -> dict:
    scored = score_message(message, lead, channel)
    score = scored["score"]
    if score >= 82:
        reply = "probable: pide ver la preview o pregunta qué propones exactamente"
    elif score >= 68:
        reply = "posible: respondería si el dolor le encaja justo ahora"
    elif score >= 50:
        reply = "frío: puede leerlo, pero parece poco urgente"
    else:
        reply = "baja probabilidad: suena genérico, arriesgado o poco creíble"
    return {**scored, "customer_reaction": reply}


def _ascii(value: object) -> str:
    import unicodedata

    return unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().lower()


def _validate_for_score(text: str, lead: dict, channel: str) -> list[str]:
    if channel == "whatsapp":
        return message_guard.validate_message(text, lead)
    errors: list[str] = []
    limit = CHANNEL_LIMITS.get(channel, 900)
    if len(text) > limit:
        errors.append("demasiado_largo")
    if len(text.strip()) < (80 if channel == "instagram" else 180):
        errors.append("demasiado_corto")
    if text.count("?") > 2:
        errors.append("demasiadas_preguntas")
    return errors


def _looks_mixed_language(normalized: str) -> bool:
    spanish = ("hola", "podria", "podriamos", "clientes", "tienda", "pedidos", "cita")
    portuguese = ("ola", "poderia", "poderiamos", "clientes", "loja", "pedidos", "marcacao")
    has_es = any(f" {word} " in f" {normalized} " for word in spanish)
    has_pt = any(f" {word} " in f" {normalized} " for word in portuguese)
    return has_es and has_pt and ("podria" in normalized or "poderia" in normalized)


def _clean_email_body(body: str) -> str:
    lines = [line.strip() for line in str(body or "").replace("\r\n", "\n").split("\n")]
    paragraphs = [line for line in lines if line]
    # 6 y no 5: con 5 se cortaba justo el párrafo de la pregunta final.
    return "\n\n".join(paragraphs[:6]).strip()


def validate_email_copy(subject: str, body: str, lead: dict) -> list[str]:
    """Última barrera de idioma/codificación para copy IA y determinista."""
    text = f"{subject}\n{body}".lower()
    normalized = _ascii(text)
    language = str(lead.get("idioma") or "").lower()
    errors = []
    if any(marker in text for marker in ("Ã", "Â", "�")):
        errors.append("codificacion_corrupta")
    if re.search(r"https?://|www\.[a-z0-9-]+\.[a-z]{2,}", normalized):
        errors.append("url_en_mensaje")
    if re.search(
        r"(?:puede estar dejando escapar|puede estar perdiendo|podria estar perdiendo"
        r"|may be losing out|might be missing out|pode estar a perder)",
        normalized,
    ):
        errors.append("muletilla_generica")
    if language.startswith("english"):
        if "¿" in text or re.search(r"\b(hola|vosotros|ustedes|uma|voce|voces|obrigad[oa])\b", normalized):
            errors.append("idioma_mezclado")
    elif language.startswith(("esp", "span")):
        if re.search(r"\b(ola|uma|voce|voces|obrigad[oa])\b", normalized) or "would you like" in normalized:
            errors.append("idioma_mezclado")
    elif language.startswith(("port", "pt")):
        if "¿" in text or re.search(r"\b(hola|vosotros|ustedes)\b", normalized) or "would you like" in normalized:
            errors.append("idioma_mezclado")
    if len(body.strip()) < 120:
        errors.append("email_demasiado_corto")
    return list(dict.fromkeys(errors))


def _log_ai_error(channel: str, error: str) -> None:
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        stamp = date.today().isoformat()
        with LOG_FILE.open("a", encoding="utf-8") as fh:
            fh.write(f"{stamp}\t{channel}\t{error}\n")
    except Exception:
        pass
