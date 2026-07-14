# -*- coding: utf-8 -*-
"""Prepare a Spain-only cold-call list with WhatsApp-callable numbers.

The script is intentionally manual-first: it sends a curated call sheet to
Telegram and writes a local JSON/Markdown report, but it never calls or messages
prospects automatically.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import date
from pathlib import Path

import notificador
from lead_guard import normalize_phone
from lead_quality import assess_lead_quality
from lead_scoring import SOFT_WEB_BLOCKS, score_lead
from lead_verifier import canonical_url
from local_paths import MOTOR
from service_intelligence import diagnose_offer

try:
    from enriquecer_banqa import enriquecer
except Exception:  # pragma: no cover - import fallback for isolated use
    enriquecer = None


AQUI = Path(__file__).resolve().parent
DEFAULT_SOURCE = MOTOR / "leads_candidates_fresh.json"
FALLBACK_SOURCE = MOTOR / "leads_raw.json"
TANDAS = AQUI / "tandas"

EXCLUDED_NICHES: set[str] = set()
EXCLUDED_NAME_TERMS = {
    "burger king",
    "carrefour",
    "decathlon",
    "domino",
    "hilton",
    "kfc",
    "lidl",
    "mango",
    "mcdonald",
    "mercadona",
    "new balance",
    "nike",
    "primark",
    "pull&bear",
    "pull bear",
    "starbucks",
    "sunglass hut",
    "the north face",
    "zara",
}
SPANISH_CALL_CITIES = [
    "Madrid, Espana",
    "Barcelona, Espana",
    "Valencia, Espana",
    "Malaga, Espana",
    "Bilbao, Espana",
    "Sevilla, Espana",
    "Alicante, Espana",
    "Zaragoza, Espana",
]
CALL_NICHES = {
    "arquitectura",
    "clinica_medica",
    "consultora_negocio",
    "despacho_legal",
    "empresa_software",
    "ecommerce_tienda",
    "gimnasio_academia",
    "hotel_alojamiento",
    "inmobiliaria_premium",
    "interiorismo_decoracion",
    "joyeria",
    "mueble_cocina",
    "optica",
    "startup_tecnologica",
    "veterinaria",
    "restaurante",
    "barberia_peluqueria",
    "estetica_belleza",
    "taller_mecanico",
    "autoescuela",
}
SPANISH_MOBILE_RE = re.compile(
    r"(?:\+?34[\s.\-]*)?([67](?:[\s.\-]*\d){8})(?!\d)"
)
SPANISH_PHONE_RE = re.compile(
    r"(?:\+?34[\s.\-]*)?([6789](?:[\s.\-]*\d){8})(?!\d)"
)


def load_source(path: Path | None = None) -> list[dict]:
    source = path or (DEFAULT_SOURCE if DEFAULT_SOURCE.exists() else FALLBACK_SOURCE)
    data = json.loads(source.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("leads", [])
    if not isinstance(data, list):
        raise ValueError(f"Formato de leads no valido en {source}")
    return [dict(item) for item in data if isinstance(item, dict)]


def is_spain_lead(lead: dict) -> bool:
    location = " ".join(
        str(lead.get(key) or "").lower()
        for key in ("pais", "ubicacion", "ciudad", "direccion")
    )
    phone = normalize_phone(lead.get("telefono") or lead.get("telefono_visible"))
    return (
        phone.startswith("34")
        or "espana" in location
        or "españa" in location
        or "spain" in location
    )


def spanish_mobile(value: str) -> str:
    phone = normalize_phone(value)
    if phone.startswith("34") and len(phone) == 11 and phone[2] in "67":
        return phone
    if len(phone) == 9 and phone[0] in "67":
        return "34" + phone
    return ""


def spanish_phone(value: str) -> str:
    phone = normalize_phone(value)
    if phone.startswith("34") and len(phone) == 11 and phone[2] in "6789":
        return phone
    if len(phone) == 9 and phone[0] in "6789":
        return "34" + phone
    return ""


def call_channel(phone: str) -> str:
    normalized = spanish_phone(phone)
    if not normalized:
        return ""
    return "whatsapp" if normalized[2] in "67" else "normal"


def extract_spanish_mobiles(text: str) -> list[str]:
    phones: list[str] = []
    for match in SPANISH_MOBILE_RE.finditer(text or ""):
        phone = spanish_mobile(match.group(1))
        if phone and phone not in phones:
            phones.append(phone)
    return phones


def extract_spanish_phones(text: str) -> list[str]:
    phones: list[str] = []
    for match in SPANISH_PHONE_RE.finditer(text or ""):
        phone = spanish_phone(match.group(1))
        if phone and phone not in phones:
            phones.append(phone)
    return phones


def enrich_phone_from_official_web(lead: dict, timeout: int = 6) -> tuple[str, str]:
    """Find a Spanish mobile on the official site when the source lacks one."""
    url = canonical_url(lead.get("web_url_verified") or lead.get("web") or "")
    if not url:
        return "", ""
    try:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 AstroNexo-CallResearch/1.0"},
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            html = response.read(300_000).decode("utf-8", errors="replace")
    except Exception:
        return "", ""
    for phone in extract_spanish_phones(html):
        return phone, url
    return "", ""


def prepare_call_lead(lead: dict, *, fetch_missing_phone: bool = True) -> dict | None:
    niche = str(lead.get("nicho") or lead.get("sector") or "").lower()
    if niche in EXCLUDED_NICHES or niche not in CALL_NICHES:
        return None
    if diagnose_offer(lead).get("diagnosis_service_key") == "no_target":
        return None
    if _looks_like_chain(lead):
        return None
    if not is_spain_lead(lead):
        return None

    result = _normalize_for_call(dict(lead))
    if enriquecer is not None:
        result = enriquecer(result)

    phone = spanish_phone(result.get("telefono") or result.get("telefono_visible"))
    phone_source = "lead_source" if phone else ""
    if not phone and fetch_missing_phone:
        phone, phone_source = enrich_phone_from_official_web(result)
    if not phone:
        return None

    result["telefono_llamada"] = phone
    result["telefono_whatsapp"] = "+" + phone
    result["call_channel"] = call_channel(phone)
    result["call_phone_source"] = phone_source
    result["country"] = "ES"
    result = assess_lead_quality(result)
    result = score_lead(result)
    if set(result.get("blocks") or []) - SOFT_WEB_BLOCKS:
        return None
    if int(result.get("commercial_priority_score", 0) or 0) < 30:
        return None
    result["call_contact_target"] = contact_target(result)
    result["call_gatekeeper_line"] = gatekeeper_line(result)
    result["call_offer"] = recommended_call_offer(result)
    result["call_offer_reason"] = offer_reason(result)
    result["call_monologue"] = build_call_monologue(result)
    result["call_strategy"] = call_strategy(result)
    return result


def _looks_like_chain(lead: dict) -> bool:
    name = str(lead.get("nombre") or "").lower()
    web = str(lead.get("web") or lead.get("web_url_verified") or "").lower()
    text = f"{name} {web}"
    return any(term in text for term in EXCLUDED_NAME_TERMS)


def _normalize_for_call(lead: dict) -> dict:
    result = dict(lead)
    result["telefono"] = normalize_phone(
        result.get("telefono") or result.get("telefono_visible")
    )
    result["country"] = "ES"
    result["idioma"] = "Espanol"
    result["web_status"] = result.get("web_status") or _legacy_web_status(result)
    result["contact_confidence"] = _contact_confidence(result)
    result.setdefault("blocks", [])
    return result


def _legacy_web_status(lead: dict) -> str:
    state = str(lead.get("web_estado") or "").lower()
    if state in {"sin_web", "no_web"} or lead.get("tiene_web") is False:
        return "none"
    if state in {"caida", "error"}:
        return "broken"
    if state == "mejorable" or lead.get("web_lento") or lead.get("web_mobile") is False:
        return "needs_refresh"
    if state == "ok" or lead.get("tiene_web") is True:
        return "good"
    return "unknown"


def _contact_confidence(lead: dict) -> float:
    phone = normalize_phone(lead.get("telefono") or lead.get("telefono_visible"))
    confidence = 0.0
    if phone.startswith("34") and len(phone) == 11:
        confidence = 0.75
    if lead.get("contact_source") in {"official_site", "official_instagram", "google_business"}:
        confidence = min(1.0, confidence + 0.1)
    if lead.get("owner_contact"):
        confidence = min(1.0, confidence + 0.2)
    return confidence


def contact_target(lead: dict) -> str:
    """Human-readable person/role to ask for on the call."""
    explicit = (
        lead.get("decision_maker_name")
        or lead.get("owner_name")
        or lead.get("contact_name")
        or lead.get("responsable")
        or lead.get("persona_contacto")
    )
    if explicit:
        return str(explicit).strip()
    niche = str(lead.get("nicho") or "")
    return {
        "clinica_medica": "dirección o la persona responsable del centro",
        "hotel_alojamiento": "dirección o la persona responsable de ventas/reservas",
        "inmobiliaria_premium": "dirección o la persona responsable de captación",
        "despacho_legal": "dirección o la persona responsable de nuevos clientes",
        "veterinaria": "dirección o la persona responsable de la clínica",
        "gimnasio_academia": "dirección o la persona responsable de altas",
        "arquitectura": "dirección del estudio",
        "interiorismo_decoracion": "la persona responsable del estudio o proyectos",
        "mueble_cocina": "la persona responsable de tienda o proyectos",
        "joyeria": "dirección o la persona responsable de tienda/marca",
        "ecommerce_tienda": "dirección o la persona responsable de ventas",
        "empresa_software": "dirección o la persona responsable de crecimiento",
        "startup_tecnologica": "la persona fundadora o responsable de producto",
        "consultora_negocio": "la persona responsable de desarrollo de negocio",
        "optica": "dirección o la persona responsable del negocio",
        "restaurante": "dirección o la persona responsable del local",
        "barberia_peluqueria": "dirección o la persona responsable del negocio",
        "estetica_belleza": "dirección o la persona responsable del centro",
        "taller_mecanico": "dirección o la persona responsable del taller",
        "autoescuela": "dirección o la persona responsable de matrículas",
    }.get(niche, "dirección o la persona responsable del negocio")


def gatekeeper_line(lead: dict) -> str:
    target = contact_target(lead)
    name = str(lead.get("nombre") or "el negocio").strip()
    return (
        f"Hola, soy Alex. ¿Me puedes pasar con {target} de {name}? "
        "Es por una idea concreta para captar, atender o vender mejor; no es una incidencia técnica ni una venta larga."
    )


def recommended_call_offer(lead: dict) -> str:
    return diagnose_offer(lead)["service_label"]


def offer_reason(lead: dict) -> str:
    return diagnose_offer(lead)["benefit"]


def build_call_monologue(lead: dict) -> str:
    name = str(lead.get("nombre") or "vuestro negocio").strip()[:54]
    city = str(lead.get("ciudad") or lead.get("ubicacion") or "España").split(",")[0][:28]
    niche = str(lead.get("nicho") or "")
    status = str(lead.get("web_status") or "unknown")

    fallback_angle = {
        "clinica_medica": "citas y consultas desde el movil",
        "hotel_alojamiento": "reservas directas sin depender tanto de comisiones",
        "inmobiliaria_premium": "convertir visitas en solicitudes cualificadas",
        "despacho_legal": "filtrar consultas y captar casos buenos sin perder tiempo",
        "veterinaria": "recordatorios y citas por WhatsApp",
        "gimnasio_academia": "inscripciones y reservas de clases",
        "arquitectura": "mostrar proyectos con una presencia mas premium",
        "interiorismo_decoracion": "convertir proyectos visuales en consultas",
        "mueble_cocina": "presentar catalogo y proyectos para captar visitas",
        "joyeria": "elevar la percepcion digital de la marca",
        "ecommerce_tienda": "vender mas con una tienda rapida y cuidada",
        "empresa_software": "desbloquear web/app o automatizaciones internas",
        "startup_tecnologica": "acelerar MVPs y piezas digitales concretas",
        "consultora_negocio": "ordenar captacion, agenda y automatizaciones",
        "optica": "activar revisiones, citas y recompra por WhatsApp",
    }.get(niche, "convertir mas visitas en contactos")
    offer = str(lead.get("call_offer") or recommended_call_offer(lead))
    reason = str(lead.get("call_offer_reason") or offer_reason(lead))

    observation = {
        "none": "no he localizado una web oficial clara y facil de encontrar",
        "broken": "la web no me cargo de forma estable",
        "needs_refresh": "vi una mejora concreta en la experiencia digital, sobre todo para movil",
        "good": "vi que ya teneis base digital, pero hay margen para hacerla vender mejor",
        "excellent": "vi buena base digital; justamente por eso se puede afinar la conversion",
        "unknown": "vi una oportunidad concreta sin querer asumir nada raro",
    }.get(status, "vi una oportunidad concreta sin querer asumir nada raro")

    target = str(lead.get("call_contact_target") or contact_target(lead))
    return (
        f"Hola, soy Alex. ¿Hablo con {target}? Te llamo por {name}, en {city}. "
        "Antes de nada: ¿te pillo bien 30 segundos o prefieres que te llame en otro momento? "
        f"He estado mirando vuestra presencia online un momento y {observation}. "
        f"Creo que os puede encajar {offer}: {reason}. "
        "No te llamo para decirte 'arregla la web'; eso normalmente lo resuelve quien ya la hizo. "
        f"La idea concreta seria {fallback_angle} como sistema para captar, atender o vender mejor, "
        "pero prefiero no explicartela a ciegas por telefono. "
        f"Si te parece bien, te preparo una nota visual corta y {_delivery_line(lead)}, sin compromiso. "
        "La miras cuando puedas y, si no encaja, me lo dices sin problema."
    )


def _delivery_line(lead: dict) -> str:
    if lead.get("call_channel") == "whatsapp":
        return "te la paso por WhatsApp"
    return "te la paso por WhatsApp o email, como te venga mejor"


def call_strategy(lead: dict) -> str:
    status = str(lead.get("web_status") or "unknown")
    offer = str(lead.get("recommended_offer") or "auditoria_digital")
    if status in {"none", "broken"}:
        opener = "abrir con oportunidad visible"
    elif status == "needs_refresh":
        opener = "abrir con mejora movil/conversion"
    else:
        opener = "abrir con auditoria suave"
    return f"{opener}; oferta={offer}; objetivo=permiso para enviar preview por WhatsApp"


def build_call_list(
    leads: list[dict],
    *,
    limit: int = 30,
    min_whatsapp: int = 5,
    min_normal: int = 5,
    fetch_missing_phone: bool = True,
    web_phone_budget: int = 30,
) -> tuple[list[dict], list[dict]]:
    candidates: list[dict] = []
    rejected: list[dict] = []
    seen: set[str] = set()
    web_phone_attempts = 0
    for lead in leads:
        has_mobile = bool(spanish_mobile(lead.get("telefono") or lead.get("telefono_visible")))
        may_fetch_phone = (
            fetch_missing_phone
            and not has_mobile
            and web_phone_attempts < max(0, int(web_phone_budget))
        )
        if may_fetch_phone:
            web_phone_attempts += 1
        prepared = prepare_call_lead(lead, fetch_missing_phone=may_fetch_phone)
        if not prepared:
            rejected.append({**lead, "rechazo": "no_apto_llamada_espana"})
            continue
        phone = prepared["telefono_llamada"]
        if phone in seen:
            rejected.append({**prepared, "rechazo": "telefono_duplicado"})
            continue
        seen.add(phone)
        candidates.append(prepared)
    candidates.sort(
        key=lambda item: (
            int(item.get("commercial_priority_score", 0) or 0),
            int(item.get("probability_score", 0) or 0),
            int(item.get("lead_quality_score", 0) or 0),
        ),
        reverse=True,
    )
    selected: list[dict] = []
    used = set()
    for channel, minimum in (("whatsapp", min_whatsapp), ("normal", min_normal)):
        for item in candidates:
            if len([x for x in selected if x.get("call_channel") == channel]) >= minimum:
                break
            if item["telefono_llamada"] in used or item.get("call_channel") != channel:
                continue
            selected.append(item)
            used.add(item["telefono_llamada"])
    for item in candidates:
        if len(selected) >= limit:
            break
        if item["telefono_llamada"] in used:
            continue
        selected.append(item)
        used.add(item["telefono_llamada"])
    return selected[:limit], rejected


def telegram_text(leads: list[dict]) -> str:
    lines = [
        f"<b>AstroNexo llamadas España — {date.today().isoformat()}</b>",
        "Manual, solo España. Objetivo: 30 fichas; minimo ideal 5 WhatsApp + 5 llamadas normales. Cercano: pregunta por la persona correcta y pide permiso para enviar preview.",
        "Clave: pide por dueño/dirección/responsable comercial, no por la persona tecnica de la web.",
        "",
    ]
    if not leads:
        lines.append("No hay móviles españoles de calidad hoy. Mejor rascar nuevas ciudades de España.")
        return "\n".join(lines)
    for index, lead in enumerate(leads, 1):
        lines.extend(
            [
                f"<b>{index}. {lead.get('nombre')}</b>",
                f"+{lead.get('telefono_llamada')} · Canal: {lead.get('call_channel')} · {lead.get('ciudad') or lead.get('ubicacion')} · {lead.get('nicho')}",
                f"Hablar con: {lead.get('call_contact_target')}",
                f"Primera frase: {lead.get('call_gatekeeper_line')}",
                f"Ofrecer: {lead.get('call_offer')}",
                f"Por que: {lead.get('call_offer_reason')}",
                f"Score: {lead.get('commercial_priority_score')}/100 · Web: {lead.get('web_status')}",
                f"Estrategia: {lead.get('call_strategy')}",
                "Nota: no hablar como tecnico web; hablar como sistema para captar, atender o vender mejor.",
                f"Monologo: {lead.get('call_monologue')}",
                "",
            ]
        )
    return "\n".join(lines).strip()


def save_outputs(leads: list[dict], rejected: list[dict]) -> tuple[Path, Path]:
    TANDAS.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    json_path = TANDAS / f"llamadas_espana_{today}.json"
    md_path = TANDAS / f"llamadas_espana_{today}.md"
    payload = {
        "date": today,
        "market": "ES",
        "channel": "manual_whatsapp_call",
        "excluded_niches": sorted(EXCLUDED_NICHES),
        "approved_count": len(leads),
        "rejected_count": len(rejected),
        "leads": leads,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_markdown(leads), encoding="utf-8")
    return json_path, md_path


def _markdown(leads: list[dict]) -> str:
    lines = [
        f"# Llamadas España {date.today().isoformat()}",
        "",
        "Solo llamadas manuales. Objetivo: pedir permiso para enviar preview por WhatsApp o email.",
        "Clave: pide por dueño/dirección/responsable comercial, no por la persona técnica de la web.",
        "",
    ]
    for index, lead in enumerate(leads, 1):
        lines.extend(
            [
                f"## {index}. {lead.get('nombre')}",
                "",
                f"- Telefono: +{lead.get('telefono_llamada')}",
                f"- Canal: {lead.get('call_channel')}",
                f"- Ciudad: {lead.get('ciudad') or lead.get('ubicacion')}",
                f"- Nicho: {lead.get('nicho')}",
                f"- Hablar con: {lead.get('call_contact_target')}",
                f"- Primera frase: {lead.get('call_gatekeeper_line')}",
                f"- Ofrecer: {lead.get('call_offer')}",
                f"- Por que: {lead.get('call_offer_reason')}",
                f"- Web: {lead.get('web_status')} ({lead.get('web_url_verified') or lead.get('web') or 'sin URL'})",
                f"- Prioridad: {lead.get('commercial_priority_score')}/100",
                f"- Estrategia: {lead.get('call_strategy')}",
                "- Nota: no hablar como técnico web; hablar como sistema para captar, atender o vender mejor.",
                f"- Monologo: {lead.get('call_monologue')}",
                "",
            ]
        )
    return "\n".join(lines)


def send_telegram_chunks(text: str) -> bool:
    ok = True
    chunk = ""
    for block in text.split("\n\n"):
        candidate = (chunk + "\n\n" + block).strip() if chunk else block
        if len(candidate) <= 3500:
            chunk = candidate
            continue
        if chunk:
            ok = bool(notificador.enviar(chunk)) and ok
        chunk = block
    if chunk:
        ok = bool(notificador.enviar(chunk)) and ok
    return ok


def refresh_spain_source() -> int:
    env = dict(os.environ)
    env["ASTRONEXO_FORCE_FRESH"] = "1"
    env["ASTRONEXO_CITIES"] = "|".join(SPANISH_CALL_CITIES)
    return subprocess.call(
        [sys.executable, "1_buscar_leads.py"],
        cwd=str(MOTOR),
        env=env,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--min-whatsapp", type=int, default=5)
    parser.add_argument("--min-normal", type=int, default=5)
    parser.add_argument("--no-fetch-web-phone", action="store_true")
    parser.add_argument("--web-phone-budget", type=int, default=30)
    parser.add_argument("--no-telegram", action="store_true")
    parser.add_argument("--refresh-source", action="store_true")
    args = parser.parse_args(argv)

    if args.refresh_source:
        code = refresh_spain_source()
        if code != 0:
            print(f"REFRESH_SOURCE_FAILED: {code}")
            return code

    leads, rejected = build_call_list(
        load_source(args.source),
        limit=args.limit,
        min_whatsapp=args.min_whatsapp,
        min_normal=args.min_normal,
        fetch_missing_phone=not args.no_fetch_web_phone,
        web_phone_budget=args.web_phone_budget,
    )
    json_path, md_path = save_outputs(leads, rejected)
    text = telegram_text(leads)
    sent = False if args.no_telegram else send_telegram_chunks(text)
    print(f"LLAMADAS_ES_APROBADAS: {len(leads)}")
    print(json_path)
    print(md_path)
    print("TELEGRAM_ENVIADO" if sent else "TELEGRAM_NO_ENVIADO")
    return 0 if leads else 2


if __name__ == "__main__":
    sys.exit(main())
