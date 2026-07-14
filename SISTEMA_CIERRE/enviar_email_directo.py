# -*- coding: utf-8 -*-
"""
ENVIADOR DE EMAIL DIRECTO — AstroNexo
=====================================
Camino simple y FIABLE para enviar emails de calidad YA:
  reserva de leads (700 con email)  ->  cualifica  ->  redacta con IA (Groq)
  ->  envía por SMTP Gmail (con reintentos)  ->  registra (no repite).

No depende de la lógica enrevesada del motor. Hace una sola cosa y la hace bien.

Uso:
    python enviar_email_directo.py --dry 5     # simula 5, enseña los mensajes
    python enviar_email_directo.py --enviar 10 # ENVÍA 10 de verdad
    python enviar_email_directo.py --enviar 50 # tope diario sensato: 50
"""
import json
import os
import re
import smtplib
import ssl
import sys
import time
from datetime import date, datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import formataddr
from pathlib import Path

import cerebro_ia
import cualificador
import market_strategy
import message_strategy
from lead_scoring import eligible_for_email, score_lead
from local_paths import MOTOR
from run_result import RunResult
from service_intelligence import diagnose_offer

AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parent
EMAIL_PAUSE = ROOT / "EMAIL_OUTREACH_PAUSED.flag"
EMAIL_SUPPRESSION = AQUI / "email_suppression.json"
RESERVA = MOTOR / "cola_leads.json"
RESERVAS_INTERNACIONALES = (
    MOTOR / "leads_raw_international.json",
    MOTOR / "leads_candidates_fresh_international.json",
    MOTOR / "cola_leads_international.json",
)
SECRETO = MOTOR / "secreto.env"
ENVIADOS = AQUI / "enviados_directo.json"
WHATSAPP_ENVIADOS = AQUI / "enviados_whatsapp_directo.json"
LOG = AQUI / "enviar_email_directo.log"
# CALIDAD > VOLUMEN (aprendido de 900 correos con 0 respuestas): 60/día de
# direcciones que rebotan quema la reputación de Gmail (Google marca "Message
# rejected") y hasta los buenos van a spam. Bajamos a 25/día de emails VERIFICADOS
# (con el filtro email_dominio_valido). Menos, pero que lleguen a un humano real.
TOPE_DIA = int(os.environ.get("ASTRONEXO_EMAILS_DIA", "60") or "60")
# ANTI-DUPLICADOS CRUZADO: DESACTIVADO por decisión del usuario (2026-07-14):
# "si enviamos un WhatsApp a la misma persona que le enviamos correos, no importa".
# El dedup DENTRO de cada canal sigue siendo absoluto (jamás repetir WhatsApp a
# WhatsApp ni email a email). Reactivable con ASTRONEXO_EVITAR_DOBLE_CANAL=1.
EVITAR_DOBLE_CANAL = os.environ.get("ASTRONEXO_EVITAR_DOBLE_CANAL", "0").strip() == "1"

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass


def reg(m):
    print("  " + m)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {m}\n")
    except Exception:
        pass


def email_outreach_paused():
    """Global kill switch shared by every cold-email entry point."""
    return EMAIL_PAUSE.exists()


def _suppressed_emails():
    try:
        data = json.loads(EMAIL_SUPPRESSION.read_text(encoding="utf-8"))
    except Exception:
        return set()
    entries = data.get("emails", data) if isinstance(data, dict) else {}
    return {
        str(address).strip().lower()
        for address in (entries.keys() if isinstance(entries, dict) else entries)
        if "@" in str(address)
    }


def _creds():
    # FIABILIDAD: si falta/está ilegible secreto.env, NO reventar con traceback;
    # devolver vacío para que _run_impl aborte limpio con un RunResult válido.
    try:
        txt = SECRETO.read_text(encoding="utf-8")
    except Exception as e:
        reg(f"[ERROR] No pude leer secreto.env: {str(e)[:80]}")
        return "", ""
    u = re.search(r"GMAIL_USER=(.+)", txt)
    p = re.search(r"GMAIL_APP_PASSWORD=(.+)", txt)
    return (u.group(1).strip() if u else "",
            (p.group(1).strip() if p else "").replace(" ", ""))


def _ya_enviados():
    if ENVIADOS.exists():
        try:
            return json.loads(ENVIADOS.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _norm_tel(value):
    """Teléfono solo con dígitos, para comparar de forma fiable entre canales."""
    return re.sub(r"\D", "", str(value or ""))


def _telefonos_whatsapp_contactados():
    """Teléfonos (normalizados) que YA fueron contactados por WhatsApp y NO son
    reintentables. Se usan para no duplicar contacto por email."""
    contactados = set()
    if not (EVITAR_DOBLE_CANAL and WHATSAPP_ENVIADOS.exists()):
        return contactados
    try:
        data = json.loads(WHATSAPP_ENVIADOS.read_text(encoding="utf-8"))
    except Exception:
        return contactados
    for phone, item in (data.get("enviados", {}) or {}).items():
        # se considera contactado salvo que esté explícitamente marcado reintentable
        if isinstance(item, dict) and item.get("status") == "failed_retryable":
            continue
        tel = _norm_tel(phone)
        if tel:
            contactados.add(tel)
    return contactados


def _registrar(email, nombre, asunto, lead=None):
    lead = market_strategy.enrich_lead(lead or {})
    d = _ya_enviados()
    d[email.lower()] = {
        "nombre": nombre,
        "asunto": asunto,
        "fecha": date.today().isoformat(),
        "market_date": market_strategy.market_date(lead.get("country", "")),
        "status": "sent",
        "country": lead.get("country", ""),
        "market_group": lead.get("market_group", ""),
        "idioma": lead.get("idioma", ""),
    }
    _write_registry(d)


def _write_registry(data):
    temp = ENVIADOS.with_suffix(ENVIADOS.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(ENVIADOS)


def reserve_email(email, name):
    key = str(email or "").strip().lower()
    data = _ya_enviados()
    if key in data:
        return False
    data[key] = {
        "nombre": name,
        "fecha": date.today().isoformat(),
        "status": "reserved",
        "reserved_at": datetime.now().isoformat(timespec="seconds"),
    }
    _write_registry(data)
    return True


def mark_email_state(email, name, status, detail=""):
    data = _ya_enviados()
    data[str(email).strip().lower()] = {
        "nombre": name,
        "fecha": date.today().isoformat(),
        "status": status,
        "detail": str(detail)[:160],
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    _write_registry(data)


def sent_today(registry=None):
    registry = registry if registry is not None else _ya_enviados()
    today = date.today().isoformat()
    return sum(
        1
        for item in registry.values()
        if isinstance(item, dict)
        and item.get("fecha") == today
        # A hard bounce still consumed an outbound send and daily reputation.
        and item.get("status") in {None, "sent", "bounced"}
    )


def remaining_daily_quota(requested, already_sent=None):
    already_sent = sent_today() if already_sent is None else int(already_sent)
    return max(0, min(int(requested), TOPE_DIA - already_sent))


def build_run_result(*, confirmed, remaining, attempted=0, failed=0):
    confirmed = max(0, int(confirmed))
    remaining = max(0, int(remaining))
    exhausted = remaining == 0 and confirmed < TOPE_DIA
    completed = confirmed >= TOPE_DIA
    return RunResult(
        status="completed" if completed else "partial",
        target=TOPE_DIA,
        minimum=TOPE_DIA,
        confirmed=confirmed,
        terminal=confirmed + int(failed),
        remaining=remaining,
        reason_code="target_reached" if completed else (
            "candidate_pool_exhausted" if exhausted else "more_emails_required"
        ),
        attempted=int(attempted),
        failed=int(failed),
    )


def emit_run_result(**kwargs):
    result = build_run_result(**kwargs)
    print(result.output_line())
    return result


def _idioma_por_ciudad(ld):
    country = market_strategy.detect_country(ld)
    if country:
        return market_strategy.language_for_country(country, ld)
    ciudad = (ld.get("ciudad") or "").lower()
    pais = (ld.get("pais") or ld.get("ubicacion") or "").lower()
    pt_ciudades = ("lisboa", "porto", "oporto", "braga", "coimbra", "faro", "aveiro",
                   "cascais", "sintra", "guimaraes", "funchal")
    if "portugal" in pais or any(c in ciudad for c in pt_ciudades):
        return "Portugues"
    return "English"


# Placeholders y basura que el scraper mete como "email" y que SIEMPRE rebotan.
_EMAIL_BASURA = {
    "contacto@ejemplo.com", "contacto@ejemplo.com", "contacto@ejemplo.com", "contacto@ejemplo.com",
    "contacto@ejemplo.com", "contacto@ejemplo.com", "contacto@ejemplo.com", "contacto@ejemplo.com",
    "contacto@ejemplo.com", "contacto@ejemplo.com", "contacto@ejemplo.com", "contacto@ejemplo.com",
}
_MX_CACHE = {}


def email_dominio_valido(email):
    """True si el email NO es placeholder y su dominio EXISTE (tiene MX/registro).

    Evita gastar envios en direcciones que van a rebotar (la causa nº1 de 0
    respuestas). Cachea por dominio. Si no se puede confirmar el DNS, se omite el
    candidato: en prospeccion es preferible perder un lead a dañar la reputacion."""
    email = str(email or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}", email):
        return False
    if email in _EMAIL_BASURA:
        return False
    local, _, dominio = email.partition("@")
    # local raro (mojibake del scraper: u003e, %20, <, >, espacios)
    if re.search(r"(u00[0-9a-f]{2}|%[0-9a-f]{2}|[<>\s])", local):
        return False
    # dominios placeholder tipicos
    if dominio in {"correo.com", "email.com", "dominio.com", "ejemplo.com",
                   "example.com", "miempresa.es", "tudominio.com"}:
        return False
    if dominio in _MX_CACHE:
        return _MX_CACHE[dominio]
    ok = False
    try:
        import dns.resolver  # dnspython
        try:
            respuesta = dns.resolver.resolve(dominio, "MX", lifetime=4)
            ok = len(respuesta) > 0
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            # sin MX: intentar A (algunos dominios reciben sin MX). NXDOMAIN = no existe.
            try:
                dns.resolver.resolve(dominio, "A", lifetime=4)
                ok = True
            except Exception:
                ok = False
    except ImportError:
        ok = False
    except Exception:
        ok = False
    _MX_CACHE[dominio] = ok
    return ok


def email_candidate(lead):
    """Strict channel gate: Gmail is reserved for verified medium/high tickets."""
    email = str(lead.get("email") or "").strip().lower()
    blocking = set(lead.get("blocks") or []) - {"web_no_confirmada"}
    strong_probability = int(lead.get("probability_score", 0) or 0) >= 65
    motor_verified = (
        bool(lead.get("email_verified"))
        and int(lead.get("legacy_quality_score", 0) or 0) >= 70
    )
    return bool(
        not blocking
        and lead.get("ticket") in {"medio", "alto"}
        and float(lead.get("contact_confidence", 0) or 0) >= 0.8
        and re.fullmatch(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", email, re.I)
        and (strong_probability or motor_verified)
    )


def is_suppressed_email_lead(lead):
    name = str(lead.get("nombre") or "").lower()
    email = str(lead.get("email") or "").lower()
    web = str(lead.get("web") or lead.get("web_url_verified") or "").lower()
    country = str(lead.get("country") or market_strategy.detect_country(lead) or "").upper()
    incompatible_name_script = (
        country in market_strategy.SUPPORTED_INTERNATIONAL
        and bool(re.search(r"[\u0400-\u04FF]", name))
    )
    public_terms = (
        "ayuntamiento",
        "câmara municipal",
        "camara municipal",
        "junta de freguesia",
        "unidade de saúde familiar",
        "unidade de cuidados",
        "centro de saúde",
        "centro de salud público",
        "policía",
        "policia",
        "municipal",
        "ministerio",
        "ministério",
    )
    public_domains = (
        ".gob.",
        ".gov.",
        ".gov.pt",
        ".gob.es",
        "min-saude.pt",
        "sns.gov.pt",
    )
    local_part, _, domain = email.partition("@")
    non_commercial_mailboxes = (
        "alerts",
        "alertas",
        "customer.care",
        "customer-care",
        "privacy",
        "privacidad",
        "lopd",
        "rgpd",
        "dpo",
        "gobiernoabierto",
        "protecciondatos",
        "proteccion.datos",
        "data.protection",
    )
    invalid_domains = (
        "example.com",
        "example.org",
        "example.net",
        "demolink.org",
    )
    chain_terms = (
        "adolfo dominguez",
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
        "padel nuestro",
        "primark",
        "pull&bear",
        "pull bear",
        "salsa jeans",
        "starbucks",
        "the north face",
        "zara",
        "canada computers",
        "best buy",
        "walmart",
        "costco",
        "home depot",
        "marriott",
        "holiday inn",
        "la fitness",
        "ymca",
        "goodlife fitness",
        "canadian tire",
        "shoppers drug mart",
        "tim hortons",
        "subway",
    )
    brand_domains = (
        "adolfodominguez.",
        "padelnuestro.",
        "salsajeans.",
    )
    return (
        any(term in name for term in public_terms)
        or any(item in email for item in public_domains)
        or local_part in non_commercial_mailboxes
        or domain in invalid_domains
        or lead.get("is_chain") is True
        or incompatible_name_script
        or any(term in f"{name} {web}" for term in chain_terms)
        or any(domain_key in email for domain_key in brand_domains)
    )


def deduplicate_email_leads(leads):
    """Keep the highest-ranked occurrence of each mailbox."""
    unique = []
    seen = set()
    for lead in leads:
        email = str(lead.get("email") or "").strip().lower()
        if not email or email in seen:
            continue
        seen.add(email)
        unique.append(lead)
    return unique


def prepare_email_lead(lead):
    prepared = dict(lead)
    prepared["legacy_quality_score"] = int(prepared.get("score", 0) or 0)
    # `tiene_email` solo significa que habia una cadena con @. El scraper antiguo
    # inventaba info@dominio para negocios sin web, causando los rebotes 550.
    # Solo confiamos en una verificacion explicita o en un email obtenido junto a
    # una web oficial. Los negocios sin web se contactan por WhatsApp/Instagram.
    explicit_verified = prepared.get("email_verified") is True or str(
        prepared.get("email_verification_status") or ""
    ).lower() in {"verified", "valid", "deliverable"}
    has_official_source = bool(
        prepared.get("web")
        or prepared.get("web_url_verified")
        or prepared.get("email_source_url")
    )
    prepared["email_verified"] = bool(explicit_verified or has_official_source)
    prepared["contact_confidence"] = (
        0.85 if prepared["email_verified"] else 0.7
    )
    prepared["contact_source"] = (
        "official_site" if prepared.get("web") else "google_business"
    )
    prepared = market_strategy.enrich_lead(prepared)
    prepared["blocks"] = []
    return score_lead(prepared)


def load_candidate_reserves(primary=RESERVA, extras=None):
    """Carga local + internacional sin permitir que una fuente tape a otra."""
    paths = [Path(primary), *(Path(path) for path in (extras if extras is not None else RESERVAS_INTERNACIONALES))]
    combined = []
    for index, path in enumerate(paths):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            if index == 0:
                raise
            continue
        items = raw.get("leads", raw) if isinstance(raw, dict) else raw
        if isinstance(items, list):
            combined.extend(item for item in items if isinstance(item, dict))
    return combined


def cargar_candidatos(limite):
    # FIABILIDAD: si la reserva no existe o está corrupta, devolver [] en vez de
    # reventar la tanda; _run_impl lo trata como "sin candidatos" y sale limpio.
    try:
        reserva = load_candidate_reserves()
    except Exception as e:
        reg(f"[ERROR] No pude leer la reserva de leads ({str(e)[:80]}).")
        return []
    ya = set(_ya_enviados().keys()) | _suppressed_emails()
    # también respetar el registro del motor para no duplicar contactos
    try:
        motor_env = json.loads((MOTOR / "highticket" / "enviados_email.json").read_text(encoding="utf-8"))
        for k, v in (motor_env.items() if isinstance(motor_env, dict) else []):
            if isinstance(v, dict) and v.get("email"):
                ya.add(v["email"].lower())
            if isinstance(k, str) and "@" in k:
                ya.add(k.lower())
    except Exception:
        pass

    # ANTI-DUPLICADOS CRUZADO: teléfonos ya contactados por WhatsApp (normalizados).
    telefonos_wa = _telefonos_whatsapp_contactados()

    pool = []
    omitidos_doble_canal = 0
    omitidos_email_malo = 0
    for l in reserva:
        if not isinstance(l, dict):
            continue
        email = (l.get("email") or "").strip()
        if not email or "@" not in email or email.lower() in ya:
            continue
        if re.search(r"(noreply|no-reply|example\.)", email, re.I):
            continue
        # El MX se valida después de puntuar y ordenar. Hacer DNS aquí recorría más
        # de 12.000 leads antes de escoger 60 y retrasaba horas el primer envío.
        if not re.fullmatch(r"[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}", email.lower()):
            omitidos_email_malo += 1
            continue
        # no escribir por email a quien ya recibió WhatsApp (mismo teléfono)
        tel = _norm_tel(l.get("telefono") or l.get("telefono_visible"))
        if tel and tel in telefonos_wa:
            omitidos_doble_canal += 1
            continue
        if is_suppressed_email_lead(l):
            continue
        scored = prepare_email_lead(l)
        if not scored.get("market_open", True):
            continue
        if not email_candidate(scored):
            continue
        scored = market_strategy.enrich_lead(scored)
        scored["_prob"] = max(
            int(scored.get("probability_score", 0) or 0),
            int(scored.get("legacy_quality_score", 0) or 0),
        )
        pool.append(scored)
    if omitidos_doble_canal:
        reg(f"[anti-dup] {omitidos_doble_canal} lead(s) omitidos: ya contactados por WhatsApp.")
    # priorizar alta probabilidad de interés (sin web / web rota primero)
    pool.sort(key=lambda x: market_strategy.market_rank(x), reverse=True)
    pool = deduplicate_email_leads(pool)
    local_quota, intl_quota = market_strategy.email_quotas(limite)
    local_quota = max(0, local_quota - sent_today_by_market("local"))
    intl_quota = max(0, intl_quota - sent_today_by_market("international"))
    # Validar DNS solo sobre un buffer de los mejores por mercado. Los objetivos
    # incluyen margen para que el umbral de calidad pueda descartar algunos sin
    # volver a recorrer toda la reserva.
    validation_targets = {
        "local": local_quota + 5,
        "international": intl_quota + 5,
        "unknown": max(10, limite - local_quota - intl_quota + 10),
    }
    validated = []
    validated_counts = {key: 0 for key in validation_targets}
    for lead in pool:
        group = str(lead.get("market_group") or "unknown")
        if group not in validation_targets:
            group = "unknown"
        if validated_counts[group] >= validation_targets[group]:
            continue
        if not email_dominio_valido(lead.get("email")):
            omitidos_email_malo += 1
            continue
        validated.append(lead)
        validated_counts[group] += 1
    pool = validated
    selected = (
        _select_by_threshold([l for l in pool if l.get("market_group") == "local"], local_quota)
        + _select_by_threshold([l for l in pool if l.get("market_group") == "international"], intl_quota)
    )
    remaining = max(0, limite - len(selected))
    if remaining:
        selected += _select_by_threshold([l for l in pool if l.get("market_group") == "unknown"], remaining)
    return selected[:limite]


def sent_today_by_market(market_group, registry=None):
    registry = registry if registry is not None else _ya_enviados()
    return sum(
        1
        for item in registry.values()
        if isinstance(item, dict)
        and item.get("status") in {None, "sent", "bounced"}
        and item.get("market_group") == market_group
        and (
            item.get("market_date")
            or item.get("fecha")
        )
        == market_strategy.market_date(item.get("country", ""))
    )


def _select_by_threshold(pool, limit):
    if limit <= 0:
        return []
    for umbral in (90, 82, 78, 74, 70):
        cand = [l for l in pool if l["_prob"] >= umbral]
        if len(cand) >= limit:
            return cand[:limit]
    return [l for l in pool if l["_prob"] >= 70][:limit]


def _prob_interes(l):
    """Embudo de calidad compartido con WhatsApp: descarta no-targets y puntúa
    la oportunidad real. (Reutiliza la lógica del enviador de WhatsApp.)"""
    import enviar_whatsapp_directo as wa
    return wa._prob_interes(l)


# Beneficio por servicio, NATIVO en cada idioma (es, pt). Antes el texto español se
# "traducía" con una lista fija de reemplazos (_pt_offer) y todo lo que no estaba en
# la lista salía MEZCLADO (español dentro de un correo portugués) -> directo a spam.
# Causa principal identificada de 900 correos con 0 respuestas.
_EMAIL_BENEFIT = {
    "whatsapp_agenda": (
        "responder dudas, filtrar interesados y llenar la agenda por WhatsApp sin hacerlo todo a mano",
        "responder perguntas, filtrar interessados e encher a agenda pelo WhatsApp sem fazer tudo manualmente",
    ),
    "reservas_whatsapp": (
        "responder dudas repetidas y llevar mas conversaciones a reserva por WhatsApp",
        "responder duvidas repetidas e levar mais conversas a reserva pelo WhatsApp",
    ),
    "ecommerce_ventas": (
        "quitar friccion entre el interes, la consulta y la venta en vuestra tienda",
        "reduzir a friccao entre o interesse, a pergunta e a venda na vossa loja",
    ),
    "bot_llamadas_agenda": (
        "atender llamadas, filtrar solicitudes y dejar la agenda con citas preparadas",
        "atender chamadas, filtrar pedidos e deixar a agenda com marcacoes preparadas",
    ),
    "captacion_local": (
        "unir vuestra visibilidad local con una landing propia que convierta visitas en consultas",
        "unir a vossa visibilidade local a uma landing propria que converta visitas em pedidos",
    ),
    "seo_local": (
        "mejorar la visibilidad local y convertirla en mas contactos reales",
        "melhorar a visibilidade local e transforma-la em mais contactos reais",
    ),
    "web_conversion": (
        "convertir las visitas de la web en reservas o solicitudes claras",
        "transformar as visitas do site em reservas ou pedidos claros",
    ),
    "business_app": (
        "ordenar la operacion con una app o portal propio, sin hojas ni pasos manuales",
        "organizar a operacao com uma app ou portal proprio, sem folhas nem passos manuais",
    ),
    "bot_prospeccion": (
        "un sistema propio que busca clientes B2B y deja oportunidades listas para "
        "contactar (podemos dejaroslo probar unos dias gratis)",
        "um sistema proprio que procura clientes B2B e deixa oportunidades prontas "
        "para contactar (podemos deixar-vos testa-lo uns dias gratis)",
    ),
    "captacion_proyectos": (
        "ordenar la presencia digital para convertir visitas en consultas de proyecto",
        "organizar a presenca digital para transformar visitas em pedidos de projeto",
    ),
    "captacion_digital": (
        "convertir busquedas en conversaciones claras con posibles clientes",
        "transformar pesquisas em conversas claras com potenciais clientes",
    ),
    "automation_comercial": (
        "automatizar tareas comerciales que hoy se hacen a mano (agenda, facturas, seguimiento)",
        "automatizar tarefas comerciais que hoje se fazem a mao (agenda, faturas, seguimento)",
    ),
    "automatizacion_comercial": (
        "automatizar tareas comerciales que hoy se hacen a mano (agenda, facturas, seguimiento)",
        "automatizar tarefas comerciais que hoje se fazem a mao (agenda, faturas, seguimento)",
    ),
}


def _email_benefit(plan, portuguese):
    if not portuguese and str(plan.get("market_language") or "").lower() == "english":
        return _english_benefit(plan)
    pair = _EMAIL_BENEFIT.get(str(plan.get("service_key") or ""))
    if pair:
        return pair[1] if portuguese else pair[0]
    # Fallback SIEMPRE nativo: jamas mezclar idiomas.
    return (
        "transformar mais conversas em clientes reais"
        if portuguese
        else "convertir mas conversaciones en clientes reales"
    )


def _english_benefit(plan):
    key = str(plan.get("service_key") or "")
    benefits = {
        "whatsapp_agenda": "respond to common questions, qualify enquiries and move more people toward booking without doing every reply manually",
        "reservas_whatsapp": "turn more inbound messages into clear bookings or sales conversations",
        "web_conversion": "turn website visits into clearer enquiries, bookings or quote requests",
        "business_app": "reduce manual admin with a simple client portal or internal workflow",
        "bot_prospeccion": "build a lead-finding system that filters prospects and prepares outreach opportunities",
        "captacion_proyectos": "make the digital presence clearer so more visitors understand the offer and enquire",
        "captacion_digital": "turn searches and profile visits into clearer conversations with potential customers",
        "automation_comercial": "automate repetitive commercial work such as scheduling, follow-up and basic qualification",
        "automatizacion_comercial": "automate repetitive commercial work such as scheduling, follow-up and basic qualification",
    }
    return benefits.get(key, "turn more digital interest into qualified conversations")


def deterministic_email(lead, when=None):
    """Correo de primer contacto: valor por delante, especifico, humano.

    Principios (aprendidos de 900 enviados con 0 respuestas):
    - Nativo por idioma (nada de traducciones a medias).
    - Beneficio CONCRETO del servicio que cura su sangrado, no "presencia online".
    - Regalo sin friccion: preview gratis hecha para ellos, la ven antes de decidir.
    - Confianza: trato directo con Alex, entrega en dias, pago por fases sin ataduras
      (formas de pago si, cifras no: los numeros los da Alex en conversacion).
    - Salida facil (opt-out) y cero promesas infladas.
    """
    name = str(lead.get("nombre") or "vuestro negocio").strip()[:70]
    country = market_strategy.detect_country(lead)
    language = market_strategy.language_for_country(country, lead)
    default_area = "your area" if language == "English" else "vuestra zona"
    city = str(lead.get("ciudad") or lead.get("ubicacion") or default_area).strip()[:40]
    portuguese = str(lead.get("idioma") or "").lower().startswith("port")
    weekend = (when or date.today()).weekday() >= 5
    plan = diagnose_offer(lead)
    if language == "English":
        plan = {**plan, "market_language": "english"}
    benefit = _email_benefit(plan, portuguese)
    # No inventar una auditoría. Si el lead contiene una observación concreta,
    # se integra en el primer párrafo; si no, el texto no afirma que se vio algo.
    observation = str(
        lead.get("diagnostico") or lead.get("web_observation") or
        lead.get("web_estado") or lead.get("web_status") or ""
    ).strip()
    observation = re.sub(r"[_-]+", " ", observation).strip()
    if observation.lower() in {"", "ok", "unknown", "activa", "active", "web", "sin web", "no web"}:
        observation = ""
    if portuguese:
        subject = f"Uma ideia concreta para {name}"[:110]
        body = (
            "Ola,\n\n"
            f"Sou o Alex, do estudio AstroNexo. Vi o {name} em {city}. "
            f"{('Reparei em ' + observation + '; ') if observation else ''}"
            f"pensei numa forma de {benefit}.\n\n"
            "Isto costuma perder contactos porque a pessoa interessada adia, pergunta "
            "por outro canal ou abandona antes de falar com alguem.\n\n"
            "Para nao ficar so numa opiniao: posso preparar uma pre-visualizacao curta, "
            "feita especificamente para voces, com 2 ou 3 melhorias visuais/operacionais "
            "e como eu montaria o primeiro fluxo.\n\n"
            "Querem que eu envie essa pre-visualizacao?"
        )
        weekend_note = "Escrevo ao sabado, por isso nao precisam de ver isto hoje."
        opt_out = "Se nao for relevante, digam-me e nao volto a escrever."
    elif language == "English":
        subject = f"A practical idea for {name}"[:110]
        body = (
            "Hi,\n\n"
            f"I'm Alex from AstroNexo Studio. I came across {name} in {city}. "
            f"{('I noticed ' + observation + '; ') if observation else ''}"
            f"I thought of a practical way to {benefit}.\n\n"
            "The cost is usually quiet: a visitor is interested, but the next step is not "
            "obvious enough, so they delay, switch channel or leave before speaking with anyone.\n\n"
            "Rather than pitch in the abstract, I can prepare a short free preview for you: "
            "2 or 3 specific visual/operational improvements and the first flow I would build.\n\n"
            "Would you like me to send that preview?"
        )
        weekend_note = "I'm writing on the weekend, so there is no need to look at this today."
        opt_out = "If this is not relevant, just tell me and I will not follow up."
    else:
        subject = f"Una idea concreta para {name}"[:110]
        body = (
            "Hola,\n\n"
            f"Soy Alex, del estudio AstroNexo. Vi {name} en {city}. "
            f"{('Me fijé en ' + observation + '; ') if observation else ''}"
            f"por eso pensé en una forma concreta de {benefit}.\n\n"
            "Esto suele costar contactos porque la persona interesada lo deja para luego, "
            "pregunta por otro canal o abandona antes de hablar con alguien.\n\n"
            "Para que no sea solo una opinion: puedo prepararos una preview corta, hecha "
            "especificamente para vosotros, con 2 o 3 mejoras visuales/operativas y como "
            "montaria el primer flujo.\n\n"
            "Os preparo esa preview?"
        )
        weekend_note = "Os escribo en sabado, asi que no hace falta que lo mireis hoy."
        opt_out = "Si no es relevante, decidmelo y no vuelvo a escribir."
    if weekend:
        body = body.replace("\n\n", f"\n\n{weekend_note}\n\n", 1)
    return subject, f"{body}\n\n{opt_out}"


def _pt_offer(value):
    replacements = (
        ("un sistema que busca leads, filtra, prepara mensajes y deja oportunidades listas para contactar",
         "um sistema que procura leads, filtra, prepara mensagens e deixa oportunidades prontas para contactar"),
        ("un asistente de WhatsApp que responde dudas, filtra interesados y agenda",
         "um assistente de WhatsApp que responde perguntas, filtra interessados e agenda"),
        ("un flujo que responde preguntas frecuentes y empuja a reserva directa",
         "um fluxo que responde perguntas frequentes e leva a reserva direta"),
        ("una tienda o flujo de compra que convierte producto y escaparate en ventas medibles",
         "uma loja ou fluxo de compra que transforma produto e montra em vendas mensuraveis"),
        ("un asistente que atiende, filtra y deja la cita o el lead preparado",
         "um assistente que atende, filtra e deixa a marcacao ou o lead preparado"),
        ("una presencia premium pensada para captar proyectos, no solo verse bonita",
         "uma presenca premium pensada para captar projetos, nao apenas ficar bonita"),
        ("una pieza simple que explique, capte contacto y lleve a conversacion",
         "uma peca simples que explique, capte contacto e leve a conversa"),
        ("un sistema pequeno que ahorra tiempo y convierte mas conversaciones en oportunidades",
         "um sistema pequeno que poupa tempo e transforma mais conversas em oportunidades"),
        ("demo corta del flujo de prospeccion", "demo curta do fluxo de prospeccao"),
        ("mini mapa de automatizacion de agenda", "mini mapa de automatizacao de agenda"),
        ("mini flujo de reservas por WhatsApp", "mini fluxo de reservas por WhatsApp"),
        ("mini propuesta de tienda/ventas", "mini proposta de loja/vendas"),
        ("mini flujo de llamada y agenda", "mini fluxo de chamada e agenda"),
        ("nota visual de captacion de proyectos", "nota visual de captacao de projetos"),
        ("nota de captacion digital", "nota de captacao digital"),
        ("nota breve de automatizacion", "nota breve de automatizacao"),
    )
    text = str(value)
    for source, target in replacements:
        text = text.replace(source, target)
    return text


def construir(nombre, ld):
    """Cualifica + redacta el email con IA, con tono según ticket. Devuelve
    (asunto, cuerpo, perfil, motor)."""
    # VERIFICAR web real: si la tiene, marcarlo para NO decir "sin web" (el cualificador
    # lo tratará como "mejora"). En email no saltamos: a sectores premium les mandamos la
    # preview igual ("tenemos trabajos como estos"), solo cambia el ángulo.
    import verificar_web
    if not (ld.get("web") or "").strip():
        web = verificar_web.tiene_web_real(nombre, ld.get("email", ""), ld.get("ciudad", ""))
        if web:
            ld = dict(ld); ld["web"] = web; ld["tiene_web"] = True
    perfil = cualificador.cualificar(nombre, ld)
    gemini = message_strategy.generate_with_gemini({**ld, "nombre": nombre}, "email")
    if gemini.get("ok"):
        return gemini["subject"], gemini["body"], perfil, message_strategy.engine_label(gemini)
    raise RuntimeError(f"gemini_copy_required:{gemini.get('error', 'generation_failed')}")


_DESPEDIDAS = (r"un saludo|um abra[çc]o|um saluto|saudaç|atenciosamente|cumprimentos|"
               r"un abrazo|saludos|abra[çc]os|atentamente|obrigad[oa]\s*[,.]?\s*$")


def _firmar(cuerpo, idioma):
    """Quita cualquier despedida/firma que el modelo haya dejado y pone UNA limpia."""
    lineas = cuerpo.rstrip().split("\n")
    # eliminar de abajo a arriba líneas de despedida o que sean solo el nombre
    while lineas:
        ult = lineas[-1].strip().lower()
        if (not ult or "alex" in ult or "astronexo" in ult
                or re.search(_DESPEDIDAS, ult, re.I)):
            lineas.pop()
        else:
            break
    cuerpo = "\n".join(lineas).rstrip()
    if isinstance(idioma, bool):
        language = "pt" if idioma else "es"
    else:
        language = str(idioma or "").lower()
    if language.startswith(("port", "pt")):
        firma = "\n\nUm abraço,\nAlex — AstroNexo Studio"
    elif language.startswith(("eng", "en")):
        firma = "\n\nBest,\nAlex — AstroNexo Studio"
    else:
        firma = "\n\nUn saludo,\nAlex — AstroNexo Studio"
    return cuerpo + firma


def enviar_smtp(server, de_email, de_nombre, para, asunto, cuerpo):
    msg = MIMEMultipart()
    msg["From"] = formataddr((de_nombre, de_email))
    msg["To"] = para
    msg["Subject"] = asunto
    msg.attach(MIMEText(cuerpo, "plain", "utf-8"))
    server.sendmail(de_email, para, msg.as_string())


def _conectar(user, pwd, intentos=3):
    """Conexión SMTP con reintentos (arregla los fallos DNS mudos del sistema viejo)."""
    ctx = ssl.create_default_context()
    for i in range(intentos):
        try:
            s = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30, context=ctx)
            s.login(user, pwd)
            return s
        except Exception as e:
            reg(f"[reintento {i+1}/{intentos}] fallo conexión SMTP: {str(e)[:80]}")
            time.sleep(5 * (i + 1))
    return None


def run(modo, n):
    if modo == "enviar" and email_outreach_paused():
        reg(f"[PAUSADO] Email bloqueado por seguridad: {EMAIL_PAUSE.name}")
        return emit_run_result(
            confirmed=sent_today(),
            remaining=remaining_daily_quota(n),
        )
    if modo != "enviar":
        return _run_impl(modo, n)
    import email_lock

    if not email_lock.acquire("email_sender"):
        reg("Email ocupado por otro proceso. Reintento en el próximo ciclo.")
        return emit_run_result(
            confirmed=sent_today(),
            remaining=remaining_daily_quota(n),
        )
    try:
        return _run_impl(modo, n)
    finally:
        email_lock.release()


def _run_impl(modo, n):
    before = sent_today()
    cupo = n if modo == "dry" else remaining_daily_quota(n, before)
    if modo == "enviar" and cupo == 0:
        reg(f"Ya se alcanzó el objetivo diario de {TOPE_DIA} emails.")
        return emit_run_result(confirmed=before, remaining=0)
    user, pwd = _creds()
    if not user or not pwd:
        reg("[ERROR] Faltan credenciales Gmail en secreto.env. Abortado.")
        return emit_run_result(confirmed=before, remaining=cupo)
    cand = cargar_candidatos(
        (cupo + 20) if modo == "enviar" else n
    )
    if not cand:
        reg("No hay candidatos nuevos con email sin contactar.")
        return emit_run_result(confirmed=before, remaining=0)
    reg("Motor de copy email -> Gemini obligatorio (sin fallback de plantilla)")

    reg(f"{'[SIMULACIÓN] ' if modo=='dry' else ''}Preparando {cupo or n} emails...")

    server = None
    if modo == "enviar":
        server = _conectar(user, pwd)
        if not server:
            reg("[ERROR] No pude conectar a Gmail tras reintentos. Abortado.")
            return emit_run_result(confirmed=before, remaining=len(cand))

    enviados = 0
    attempted = 0
    failed = 0
    skipped_quality = 0   # VISIBILIDAD: cuerpo corto / sin asunto
    skipped_redact = 0    # VISIBILIDAD: error al redactar
    for i, ld in enumerate(cand, 1):
        if modo == "enviar" and enviados >= cupo:
            break
        nombre = ld.get("nombre", "negocio")
        email = ld["email"].strip()
        try:
            asunto, cuerpo, perfil, motor = construir(nombre, ld)
            cuerpo = _firmar(cuerpo, ld.get("idioma", ""))
            copy_errors = message_strategy.validate_email_copy(asunto, cuerpo, ld)
            if copy_errors:
                reg(f"[skip-calidad] {nombre}: {', '.join(copy_errors)}")
                skipped_quality += 1
                continue
            # control de calidad: el cuerpo sin la firma debe tener contenido real
            cuerpo_sin_firma = re.split(r"\n\n(?:Um abra|Un salud)", cuerpo)[0].strip()
            if len(cuerpo_sin_firma) < 60 or not asunto:
                reg(f"[skip-calidad] {nombre}: cuerpo demasiado corto, no se envía")
                skipped_quality += 1
                continue
        except Exception as e:
            reg(f"[skip] {nombre}: error redactando ({str(e)[:60]})")
            skipped_redact += 1
            continue

        if modo == "dry":
            reg(f"\n--- {i}. {nombre} <{email}> [{ld['idioma']}] motor:{motor}")
            reg(f"    servicio: {perfil['servicio_label']} | ticket: {perfil['ticket']}")
            reg(f"    ASUNTO: {asunto}")
            for linea in cuerpo.split("\n"):
                reg(f"    | {linea}")
            continue

        if not reserve_email(email, nombre):
            reg(f"[salto] {nombre} <{email}>: ya reservado o enviado.")
            continue
        try:
            attempted += 1
            enviar_smtp(server, user, "Alex — AstroNexo Studio", email, asunto, cuerpo)
            _registrar(email, nombre, asunto, ld)
            enviados += 1
            reg(f"[{enviados}/{len(cand)}] ENVIADO a {nombre} <{email}> ({perfil['ticket']} | {motor})")
        except Exception as e:
            reg(f"[fallo envío] {nombre} <{email}>: {str(e)[:80]}")
            mark_email_state(email, nombre, "send_unknown", str(e))
            # FIABILIDAD: si la conexión cayó (closed/timeout/desconexión), reconectar
            # y REINTENTAR este mismo lead una vez para no perderlo en silencio.
            err = str(e).lower()
            transitorio = any(h in err for h in ("closed", "timed out", "timeout",
                                                 "disconnect", "connection", "reset"))
            recuperado = False
            if transitorio:
                server = _conectar(user, pwd)
                if not server:
                    reg("[ERROR] Conexión perdida y no recuperable. Paro aquí.")
                    failed += 1
                    break
                try:
                    enviar_smtp(server, user, "Alex — AstroNexo Studio", email, asunto, cuerpo)
                    _registrar(email, nombre, asunto, ld)
                    enviados += 1
                    recuperado = True
                    reg(f"[{enviados}/{len(cand)}] ENVIADO (reintento) a {nombre} <{email}> "
                        f"({perfil['ticket']} | {motor})")
                except Exception as e2:
                    reg(f"[fallo envío 2] {nombre} <{email}>: {str(e2)[:80]}")
                    mark_email_state(email, nombre, "send_unknown", str(e2))
            if not recuperado:
                failed += 1
        # limitación prudente entre envíos
        if i < len(cand):
            time.sleep(8)

    if server:
        try: server.quit()
        except Exception: pass
    if modo == "enviar":
        # VISIBILIDAD: "HECHO: N" lo lee el orquestador; no cambiar ese formato.
        reg(f"\n=== HECHO: {enviados} emails enviados de verdad. Registrados en enviados_directo.json ===")
        reg(f"=== RESUMEN email -> enviados:{enviados} | intentos:{attempted} | "
            f"fallos:{failed} | saltados-calidad:{skipped_quality} | "
            f"errores-redaccion:{skipped_redact} ===")
        total = sent_today()
        return emit_run_result(
            confirmed=total,
            remaining=max(0, len(cand) - attempted),
            attempted=attempted,
            failed=failed,
        )
    else:
        reg(f"\n=== Simulación: {len(cand)} emails listos. Ejecuta con --enviar para mandarlos. ===")
        return None


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(0)
    modo = "enviar" if "--enviar" in args else "dry"
    n = 5
    for a in args:
        if a.isdigit():
            n = int(a)
    if modo == "enviar":
        n = min(n, TOPE_DIA)
    run(modo, n)
