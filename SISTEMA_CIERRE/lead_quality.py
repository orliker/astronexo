# -*- coding: utf-8 -*-
"""Lead quality guardrails before premium outreach scoring.

This layer does not try to sell. It answers a colder question first:
is this business real, reachable, locally consistent and worth deep verification?
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from lead_guard import normalize_phone, normalize_text


DIRECTORY_HOSTS = {
    "booking.com",
    "facebook.com",
    "google.com",
    "instagram.com",
    "linkedin.com",
    "paginasamarillas.es",
    "restaurantguru.com",
    "thefork.es",
    "thefork.pt",
    "tripadvisor.com",
    "yelp.com",
}

HIGH_VALUE_NICHES = {
    "arquitectura",
    "clinica_medica",
    "consultora_negocio",
    "despacho_legal",
    "empresa_software",
    "ecommerce_tienda",
    "hotel_alojamiento",
    "inmobiliaria_premium",
    "interiorismo_decoracion",
    "joyeria",
    "mueble_cocina",
    "startup_tecnologica",
}

GENERIC_NAME_PATTERNS = (
    r"^\s*(bar|cafe|cafeteria|restaurante|tienda|peluqueria)\s*$",
    r"^\s*(sin nombre|unknown|n/?a|negocio)\s*$",
)


def assess_lead_quality(lead: dict) -> dict:
    """Return a copy enriched with quality score, reasons and hard blocks.

    The score is intentionally evidence-heavy. Strong leads usually have at least
    a mobile phone plus one identity anchor: address, coordinates, official web,
    official social profile, email domain, reviews or source id.
    """
    result = dict(lead)
    reasons: list[str] = []
    warnings: list[str] = []
    blocks = list(result.get("blocks") or [])
    score = 0

    name = str(result.get("nombre") or "").strip()
    normalized_name = normalize_text(name)
    city = normalize_text(result.get("ciudad") or result.get("ubicacion"))
    niche = normalize_text(result.get("nicho") or result.get("sector"))
    phone = normalize_phone(result.get("telefono") or result.get("telefono_visible"))
    email = str(result.get("email") or "").strip().lower()
    web = str(result.get("web") or result.get("web_url_verified") or "").strip()
    host = _host(web)

    if len(normalized_name) >= 4 and not _generic_name(normalized_name):
        score += 16
        reasons.append("nombre_especifico")
    else:
        warnings.append("nombre_generico_o_debil")

    if city:
        score += 9
        reasons.append("ubicacion_presente")
    else:
        warnings.append("sin_ubicacion")

    if niche:
        score += 8
        reasons.append("nicho_presente")
    else:
        warnings.append("sin_nicho")

    if phone.startswith(("34", "351")) and 11 <= len(phone) <= 12:
        score += 18
        reasons.append("telefono_es_pt")
    elif phone:
        score += 8
        warnings.append("telefono_no_es_pt")
    else:
        warnings.append("sin_telefono")

    if email and "@" in email:
        score += 8
        reasons.append("email_presente")
        domain = email.rsplit("@", 1)[1]
        if domain and host and domain in host:
            score += 8
            reasons.append("email_coincide_web")

    if web:
        if _is_directory_host(host):
            warnings.append("web_es_directorio")
            score += 1
        else:
            score += 10
            reasons.append("web_no_directorio")

    if result.get("web_url_verified"):
        score += 10
        reasons.append("web_verificada")
    if float(result.get("web_confidence", 0) or 0) >= 0.8:
        score += 8
        reasons.append("confianza_web_alta")
    if result.get("instagram") or result.get("facebook") or result.get("tiene_social"):
        score += 6
        reasons.append("senal_social")
    if result.get("direccion"):
        score += 6
        reasons.append("direccion")
    if result.get("lat") and result.get("lon"):
        score += 6
        reasons.append("coordenadas")
    if result.get("id"):
        score += 5
        reasons.append("id_fuente")
    source = str(result.get("call_phone_source") or result.get("contact_source") or "").lower()
    if source in {"official_site", "google_business", "lead_source"} or source.startswith("http"):
        score += 6
        reasons.append("telefono_con_fuente")
    elif phone and not (result.get("direccion") or result.get("lat") or result.get("lon") or result.get("web_url_verified")):
        warnings.append("telefono_sin_evidencia_local")
    if _int(result.get("review_count")) >= 30:
        score += 5
        reasons.append("reviews_suficientes")
    if niche in HIGH_VALUE_NICHES:
        score += 5
        reasons.append("nicho_alto_valor")

    if result.get("business_status") == "closed" or result.get("cerrado"):
        blocks.append("negocio_cerrado")
    if _is_directory_host(host) and not (email or phone or result.get("direccion")):
        blocks.append("fuente_directorio_sin_contacto")
    if phone and not (result.get("direccion") or result.get("lat") or result.get("lon") or result.get("web_url_verified") or result.get("id")):
        blocks.append("contacto_sin_evidencia_local")
    if score < 32 and not result.get("web_url_verified"):
        blocks.append("calidad_lead_insuficiente")

    result["lead_quality_score"] = min(100, score)
    result["lead_quality_reasons"] = list(dict.fromkeys(reasons))
    result["lead_quality_warnings"] = list(dict.fromkeys(warnings))
    result["blocks"] = list(dict.fromkeys(blocks))
    return result


def _host(value: str) -> str:
    if not value:
        return ""
    parsed = urlparse(value if "://" in value else f"https://{value}")
    return (parsed.netloc or "").lower().split(":", 1)[0].removeprefix("www.")


def _is_directory_host(host: str) -> bool:
    return any(host == item or host.endswith("." + item) for item in DIRECTORY_HOSTS)


def _generic_name(value: str) -> bool:
    return any(re.search(pattern, value, re.I) for pattern in GENERIC_NAME_PATTERNS)


def _int(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0
