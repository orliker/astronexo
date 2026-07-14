# -*- coding: utf-8 -*-
"""Build an evidence-backed WhatsApp batch before the sender is allowed to run."""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import sys
import time
from datetime import date, datetime
from pathlib import Path

import cerebro_ia
import cualificador
import message_guard
import message_strategy
from campaign_store import CampaignStore
from lead_guard import critical_blocks, deduplicate_leads, normalize_phone
from lead_intent import assess_closing_intent, eligible_for_daily_outreach
from lead_quality import assess_lead_quality
from lead_scoring import eligible_for_whatsapp, is_mobile_es_pt, score_lead
from lead_verifier import (
    canonical_url,
    classify_web,
    fetch_web,
    identity_matches,
    verify_lead,
)
from outreach_learning import apply_learning_adjustment, service_learning_adjustments
from service_intelligence import diagnose_offer
from local_paths import MOTOR


AQUI = Path(__file__).resolve().parent
TANDAS = AQUI / "tandas"
CAMPAIGN_DB = AQUI / "data" / "campaigns.db"
REG_WA_RESP = AQUI / "auto_respondidos_wa.json"
DEFAULT_SOURCE = MOTOR / "leads_candidates_fresh.json"
FALLBACK_SOURCE = MOTOR / "leads_raw.json"
SEARCH_TIMEOUT_SECONDS = 5
WEB_FETCH_TIMEOUT_SECONDS = 5
MAX_DISCOVERY_FETCHES = 3
USE_AI_COPY = os.environ.get("ASTRONEXO_USE_AI_COPY", "0").strip() == "1"

DIRECTORY_DOMAINS = {
    "instagram.com",
    "facebook.com",
    "tripadvisor.com",
    "thefork.es",
    "thefork.pt",
    "google.com",
    "yelp.com",
    "paginasamarillas.es",
    "restaurantguru.com",
    "booking.com",
    "linkedin.com",
}
APPOINTMENT_NICHES = {
    "barberia_peluqueria",
    "estetica_belleza",
    "clinica_medica",
    "veterinaria",
    "gimnasio_academia",
    "tatuaje",
}
DISCOVERY_NICHE_HINTS = {
    "arquitectura": ("arquitectura", "estudio"),
    "clinica_medica": ("clinica", "citas"),
    "consultora_negocio": ("consultoria", "empresa"),
    "despacho_legal": ("abogados", "despacho"),
    "empresa_software": ("software", "soluciones"),
    "ecommerce_tienda": ("tienda online", "ecommerce"),
    "hotel_alojamiento": ("hotel", "reservas"),
    "inmobiliaria_premium": ("inmobiliaria", "propiedades"),
    "interiorismo_decoracion": ("interiorismo", "proyectos"),
    "joyeria": ("joyeria", "tienda"),
    "mueble_cocina": ("cocinas", "muebles"),
    "restaurante": ("restaurante", "reservas"),
}


class InsufficientQualifiedLeads(RuntimeError):
    pass


def select_batch(
    candidates: list[dict],
    objective: int = 20,
    minimum: int = 10,
) -> tuple[list[dict], list[dict]]:
    unique, rejected = deduplicate_leads(candidates)
    eligible = []
    for lead in unique:
        if eligible_for_whatsapp(lead):
            eligible.append(lead)
        else:
            rejected.append({**lead, "rechazo": "no_elegible_whatsapp"})
    eligible.sort(
        key=lambda item: item.get(
            "commercial_priority_score",
            item.get("probability_score", 0),
        ),
        reverse=True,
    )
    selected = eligible[:objective]
    if len(selected) < minimum:
        raise InsufficientQualifiedLeads(
            f"Solo {len(selected)} leads cumplen los bloqueos críticos; mínimo {minimum}."
        )
    return selected, rejected


def load_source(path: Path | None = None) -> list[dict]:
    source = path or (DEFAULT_SOURCE if DEFAULT_SOURCE.exists() else FALLBACK_SOURCE)
    data = json.loads(source.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("leads", [])
    if not isinstance(data, list):
        raise ValueError(f"Formato de leads no válido en {source}")
    return [dict(item) for item in data if isinstance(item, dict)]


def load_contacted() -> set[str]:
    contacted: set[str] = set()
    for path in (
        AQUI / "enviados_whatsapp_directo.json",
        AQUI / "enviados_directo.json",
        MOTOR / "contactos.json",
    ):
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if path.name == "enviados_whatsapp_directo.json":
            contacted.update(data.get("enviados", {}).keys())
            continue
        for key, value in data.items() if isinstance(data, dict) else []:
            if key != "_meta":
                contacted.add(str(key).strip().lower())
            if isinstance(value, dict):
                phone = normalize_phone(value.get("telefono"))
                email = str(value.get("email") or "").strip().lower()
                if phone:
                    contacted.add(phone)
                if email:
                    contacted.add(email)
    return contacted


def open_for_outreach_date(lead: dict, when: date | None = None) -> bool:
    target = when or date.today()
    if target.weekday() == 5:
        return lead.get("opens_saturday") is True
    if target.weekday() == 6:
        return lead.get("opens_sunday") is True
    return True


def discover_official_web(lead: dict) -> tuple[dict, list[str], bool]:
    """Search public results and return fetched pages, candidates and search status."""
    explicit = canonical_url(lead.get("web", ""))
    if explicit:
        return {explicit: fetch_web(explicit)}, [], False

    try:
        from ddgs import DDGS
    except ImportError:
        return {}, [], False

    business = str(lead.get("nombre") or "").strip()
    city = str(lead.get("ciudad") or lead.get("ubicacion") or "").strip()
    if not business:
        return {}, [], False

    fetched: dict[str, dict] = {}
    candidates: list[str] = []
    ranked: list[tuple[int, str, dict]] = []
    completed_queries = 0
    niche = str(lead.get("nicho") or lead.get("sector") or "").strip().lower()
    hints = " ".join(DISCOVERY_NICHE_HINTS.get(niche, ()))
    queries = [
        f'"{business}" "{city}" web oficial',
        f'"{business}" "{city}" contacto',
        f'"{business}" "{city}" {hints} sitio oficial'.strip(),
    ]
    try:
        from ddgs.exceptions import DDGSException
    except ImportError:
        DDGSException = Exception
    try:
        with DDGS(timeout=SEARCH_TIMEOUT_SECONDS) as search:
            for query in queries:
                try:
                    results = list(
                        search.text(
                            query,
                            max_results=6,
                            backend="duckduckgo",
                        )
                        or []
                    )
                except DDGSException as error:
                    # ddgs >= 9 LANZA excepción con cero resultados. Cero resultados
                    # es un resultado VÁLIDO (es justo la señal de "sin web oficial");
                    # solo los errores de red invalidan la búsqueda.
                    if "no results" in str(error).lower():
                        completed_queries += 1
                        continue
                    return fetched, candidates, False
                completed_queries += 1
                for result in results:
                    url = canonical_url(result.get("href") or result.get("url") or "")
                    if not url:
                        continue
                    host = url.removeprefix("https://")
                    if any(host == blocked or host.endswith("." + blocked) for blocked in DIRECTORY_DOMAINS):
                        continue
                    if url in candidates:
                        continue
                    rank = _discovery_result_rank(lead, result, url)
                    if rank < 2:
                        continue
                    candidates.append(url)
                    ranked.append((rank, url, dict(result)))
                    ranked.sort(key=lambda item: item[0], reverse=True)
                    candidates = [item[1] for item in ranked[:MAX_DISCOVERY_FETCHES]]
                    if url not in candidates:
                        continue
                    page = fetch_web(url, timeout=WEB_FETCH_TIMEOUT_SECONDS)
                    if page.get("ok") and identity_matches(lead, page.get("title", ""), url):
                        fetched[url] = page
                        return fetched, candidates, True
                    if len(candidates) >= MAX_DISCOVERY_FETCHES:
                        break
                if len(candidates) >= MAX_DISCOVERY_FETCHES:
                    break
    except Exception:
        return fetched, candidates, False
    return fetched, candidates, completed_queries == len(queries)


def _discovery_result_rank(lead: dict, result: dict, url: str) -> int:
    """Rank search results before spending fetch budget."""
    title = str(result.get("title") or "")
    body = str(result.get("body") or "")
    text = f"{title} {body}"
    host = url.removeprefix("https://")
    business_tokens = {
        token
        for token in str(lead.get("nombre") or "").lower().replace("&", " ").split()
        if len(token) >= 4
    }
    normalized = text.lower()
    score = 0
    if identity_matches(lead, title, url):
        score += 4
    if business_tokens and any(token in host for token in business_tokens):
        score += 3
    if str(lead.get("ciudad") or "").strip().lower() in normalized:
        score += 1
    if any(word in normalized for word in ("oficial", "contacto", "reservas", "servicios")):
        score += 1
    if any(host == blocked or host.endswith("." + blocked) for blocked in DIRECTORY_DOMAINS):
        score -= 5
    return score


def verify_candidate(lead: dict, contacted: set[str]) -> dict:
    fetched, guessed, search_completed = discover_official_web(lead)
    result = verify_lead(
        lead,
        contacted=contacted,
        fetched=fetched,
        guessed_urls=guessed,
        search_completed=search_completed,
    )
    result = enrich_conversion_evidence(result, fetched)
    result = enrich_public_listing_evidence(result)
    result["blocks"] = list(
        dict.fromkeys(result.get("blocks", []) + critical_blocks(result, contacted))
    )
    # ENRIQUECIMIENTO BANQA: deriva señales (premium_positioning, automation_fit,
    # growth_signals, multiple_locations) que el scraper no rellena, para que el
    # scoring puntúe los leads tipo BANQA como lo que son. Conservador: no inventa.
    try:
        from enriquecer_banqa import enriquecer
        result = enriquecer(result)
    except Exception:
        pass  # si falla el enriquecedor, seguimos con el lead tal cual (no romper)
    result = assess_lead_quality(result)
    result = score_lead(result)
    result = assess_closing_intent({**result, "_channel": "whatsapp"})
    return result


def enrich_conversion_evidence(lead: dict, fetched: dict[str, dict]) -> dict:
    """Record an appointment gap only from a verified official page."""
    result = dict(lead)
    pages = [page for page in (fetched or {}).values() if page.get("ok")]
    niche = str(result.get("nicho") or result.get("sector") or "").lower()
    if (
        niche in APPOINTMENT_NICHES
        and pages
        and float(result.get("web_confidence", 0) or 0) >= 0.8
        and not any(page.get("has_booking_flow") for page in pages)
    ):
        result["missing_booking"] = True
        result["automation_fit"] = True
        evidence = list(result.get("evidence") or [])
        evidence.append("sin_reserva_online_visible")
        result["evidence"] = list(dict.fromkeys(evidence))
    return result


def enrich_public_listing_evidence(lead: dict, when: date | None = None) -> dict:
    """Keep only facts the public listing actually proves for weekend outreach."""
    result = dict(lead)
    target = when or date.today()
    weekend_marker = None
    if target.weekday() == 5 and result.get("opens_saturday") is True:
        weekend_marker = "horario_sabado_publicado"
    elif target.weekday() == 6 and result.get("opens_sunday") is True:
        weekend_marker = "horario_domingo_publicado"
    if not weekend_marker:
        return result
    if not all(str(result.get(field) or "").strip() for field in ("id", "direccion", "horario")):
        return result
    evidence = list(result.get("evidence") or [])
    evidence.extend(("ficha_publica_verificada", weekend_marker))
    result["evidence"] = list(dict.fromkeys(evidence))
    return result


def verify_candidates_parallel(
    leads: list[dict],
    contacted: set[str],
    max_workers: int = 6,
) -> list[dict]:
    """Verify independent candidates concurrently while preserving input order."""
    if not leads:
        return []
    results: list[dict | None] = [None] * len(leads)
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(verify_candidate, lead, contacted): index
            for index, lead in enumerate(leads)
        }
        for future in concurrent.futures.as_completed(futures):
            index = futures[future]
            try:
                results[index] = future.result()
            except Exception as error:
                results[index] = {
                    **leads[index],
                    "blocks": ["verificacion_excepcion"],
                    "verification_error": str(error)[:160],
                }
    return [item for item in results if item is not None]


def preliminary_rank(lead: dict) -> tuple[int, int, int, int]:
    phone = normalize_phone(lead.get("telefono") or lead.get("telefono_visible"))
    niche = str(lead.get("nicho") or "")
    high_value = int(
        any(
            key in niche
            for key in (
                "hotel",
                "clinic",
                "inmobil",
                "consult",
                "software",
                "startup",
                "legal",
                "veterin",
                "gimnasio",
            )
        )
    )
    legacy_need = int(
        lead.get("tiene_web") is False
        or str(lead.get("web_estado") or "") in {"sin_web", "no_web", "caida", "mejorable"}
    )
    active_social = int(bool(lead.get("instagram") or lead.get("tiene_social")))
    quality = int(assess_lead_quality(lead).get("lead_quality_score", 0))
    # PRIORIDAD MÁXIMA para nichos donde el dueño usa su móvil = casi seguro tiene
    # WhatsApp (barberías, estética, peluquerías, clínicas, gimnasios, veterinaria...).
    # Los restaurantes suelen tener fijo sin WhatsApp -> se hunden al final.
    wa_likely = int(
        any(
            key in niche
            for key in (
                "barber", "peluqu", "estetic", "belleza", "clinic", "dental",
                "fisio", "gimnasio", "veterin", "optic", "tatua", "spa",
            )
        )
    )
    return wa_likely, high_value, active_social, legacy_need, int(bool(phone)), quality


# Sustantivo cálido y VERDADERO por nicho: referencia lo que el negocio hace
# (no inventa nada; el nicho es un hecho del lead). Para que la apertura suene a
# persona que miró ESE negocio, no a "tu ficha pública" genérica.
_NICHE_THING_ES = {
    "joyeria": "las piezas", "mueble_cocina": "los proyectos de mueble y cocina",
    "interiorismo_decoracion": "los proyectos de interiorismo", "arquitectura": "los proyectos",
    "fotografia_pro": "el trabajo de fotografía", "ecommerce_tienda": "la tienda",
    "moda": "la tienda", "boutique": "la tienda", "restaurante": "el restaurante",
    "clinica_medica": "la clínica", "veterinaria": "la clínica veterinaria",
    "optica": "la óptica", "gimnasio_academia": "el centro",
    "barberia_peluqueria": "el salón", "estetica_belleza": "el trabajo",
    "tatuaje": "el estudio", "hotel_alojamiento": "el alojamiento",
    "inmobiliaria_premium": "los inmuebles", "despacho_legal": "el despacho",
    "agencia_marketing": "el trabajo", "autoescuela": "la autoescuela",
    "taller_mecanico": "el taller",
}
_NICHE_THING_PT = {
    "joyeria": "as peças", "mueble_cocina": "os projetos de mobiliário e cozinha",
    "interiorismo_decoracion": "os projetos de decoração", "arquitectura": "os projetos",
    "fotografia_pro": "o trabalho de fotografia", "ecommerce_tienda": "a loja",
    "moda": "a loja", "boutique": "a loja", "restaurante": "o restaurante",
    "clinica_medica": "a clínica", "veterinaria": "a clínica veterinária",
    "optica": "a ótica", "gimnasio_academia": "o centro",
    "barberia_peluqueria": "o salão", "estetica_belleza": "o trabalho",
    "tatuaje": "o estúdio", "hotel_alojamiento": "o alojamento",
    "inmobiliaria_premium": "os imóveis", "despacho_legal": "o escritório",
    "agencia_marketing": "o trabalho", "autoescuela": "a escola de condução",
    "taller_mecanico": "a oficina",
}


def _niche_opener(name: str, city: str, niche: str, variant: int, *, portuguese: bool) -> str:
    """Apertura cálida que nombra lo que el negocio hace (verdadero por nicho)."""
    if portuguese:
        thing = _NICHE_THING_PT.get(niche)
        if not thing:
            return [
                f"Estive a conhecer o {name} em {city} e gostei da forma como trabalham.",
                f"Estive a espreitar o {name} em {city} e fiquei com vontade de escrever.",
                f"Vi o {name} em {city} e nota-se o cuidado que têm.",
                f"Cruzei-me com o {name} em {city} e chamou-me a atenção.",
            ][variant]
        return [
            f"Estive a ver {thing} do {name} em {city} e gostei da forma como trabalham.",
            f"Estive a espreitar {thing} do {name} em {city} e fiquei com vontade de escrever.",
            f"Vi {thing} do {name} em {city} e nota-se o cuidado que têm.",
            f"Cruzei-me com {thing} do {name} em {city} e chamou-me a atenção.",
        ][variant]
    thing = _NICHE_THING_ES.get(niche)
    if not thing:
        return [
            f"Estuve conociendo {name} en {city} y me gustó cómo lo lleváis.",
            f"Estuve mirando {name} en {city} y me quedé con ganas de escribiros.",
            f"Vi {name} en {city} y se nota que le ponéis cuidado.",
            f"Me crucé con {name} en {city} y me llamó la atención.",
        ][variant]
    return [
        f"Estuve viendo {thing} de {name} en {city} y me gustó cómo lo lleváis.",
        f"Estuve mirando {thing} de {name} en {city} y me quedé con ganas de escribiros.",
        f"Vi {thing} de {name} en {city} y se nota que le ponéis cuidado.",
        f"Me crucé con {thing} de {name} en {city} y me llamó la atención.",
    ][variant]


def deterministic_premium_message(lead: dict, when: date | None = None) -> dict:
    """Reliable evidence-based copy when cloud generation is unavailable."""
    plan = diagnose_offer(lead)
    if plan.get("diagnosis_service_key") == "no_target":
        return {
            "texto": "",
            "motor": "lead_bloqueado",
            "fallback": True,
            "quality_errors": ["lead_excluido_no_target"],
            "fingerprint": "",
        }
    name = str(lead.get("nombre") or "vuestro negocio").strip()[:48]
    city = str(lead.get("ciudad") or lead.get("ubicacion") or "vuestra zona").strip()[:28]
    niche = str(lead.get("nicho") or "")
    status = str(lead.get("web_status") or "unknown")
    portuguese = str(lead.get("idioma") or "").lower().startswith("port")
    seed = f"{lead.get('telefono', '')}|{name}|{status}"
    digest = int(hashlib.sha256(seed.encode("utf-8")).hexdigest(), 16)
    observation_variant = digest % 4
    closing_variant = (digest // 4) % 4

    if portuguese:
        benefit = _message_benefit(plan, portuguese=True)
        observations = {
            "unknown": [
                f"Encontrei a ficha pública do {name} em {city} e estive a conhecer o negócio.",
                f"Estive a rever como o {name} aparece online em {city}.",
                f"Encontrei a presença pública do {name} em {city} e pensei numa ideia para vos mostrar.",
                f"Estive a conhecer a presença online do {name} em {city}.",
            ],
            "broken": [
                f"Ao rever o site oficial do {name}, tive dificuldade em abri-lo corretamente.",
                f"Testei o site oficial do {name} e a página não terminou de carregar.",
                f"Encontrei o site oficial do {name}, mas não consegui abri-lo de forma estável.",
                f"Ao abrir o site oficial do {name}, a experiência ficou bloqueada durante o carregamento.",
            ],
            "needs_refresh": [
                f"Ao rever o site do {name}, vi uma melhoria concreta para a experiência em telemóvel.",
                f"Analisei o site do {name} e encontrei uma oportunidade simples de o tornar mais direto.",
                f"No site do {name}, reparei num ponto prático que pode facilitar a navegação móvel.",
                f"Vi o site do {name} e surgiu-me uma forma de simplificar a experiência dos clientes.",
            ],
            "none": [
                f"Ao procurar o {name} em {city}, não encontrei um site oficial fácil de localizar.",
                f"Encontrei a ficha do {name} em {city}, mas não um site oficial claramente visível.",
                f"Procurei a presença oficial do {name} em {city} e o site não apareceu de forma clara.",
                f"Ao pesquisar o {name} em {city}, foi difícil localizar um site oficial.",
            ],
        }
        evidence = set(lead.get("evidence") or [])
        weekend_listing = {
            "ficha_publica_verificada",
            "horario_sabado_publicado",
        } <= evidence or {
            "ficha_publica_verificada",
            "horario_domingo_publicado",
        } <= evidence
        if weekend_listing:
            day = "sábado" if "horario_sabado_publicado" in evidence else "domingo"
            observation = [
                f"Encontrei a ficha pública de {name} em {city} e vi o horário publicado para {day}.",
                f"Ao consultar a ficha pública de {name} em {city}, reparei no horário de {day}.",
                f"Vi na ficha pública de {name} em {city} que têm horário publicado ao {day}.",
                f"Estive a ver a ficha pública de {name} em {city} e reparei que atendem ao {day}.",
            ][observation_variant]
        elif lead.get("missing_booking") and "sin_reserva_online_visible" in evidence:
            observation = (
                f"No site oficial do {name}, não encontrei uma opção visível para marcação online."
            )
        elif status == "needs_refresh" and "slow:True" in evidence:
            observation = f"Ao abrir o site do {name}, o carregamento demorou mais do que esperava."
        elif status == "needs_refresh" and "mobile:False" in evidence:
            observation = f"Ao rever o site do {name}, vi que a experiência em telemóvel pode ser simplificada."
        elif status in {"unknown", "good", "excellent"}:
            observation = _niche_opener(name, city, niche, observation_variant, portuguese=True)
        else:
            observation = observations.get(status, observations["unknown"])[observation_variant]
        closings = [
            f"A ideia é {benefit}. Posso preparar uma nota curta adaptada ao negócio. Quer vê-la por aqui?",
            f"Pensei numa forma simples de {benefit}. Posso mostrar-lhe um mini fluxo, sem compromisso. Quer ver?",
            f"Seria uma proposta curta para {benefit}. Se quiser, preparo uma prévia específica. Envio-lhe por aqui?",
            f"Tenho uma ideia para {benefit}, sem complicar o processo. Quer que lhe mostre uma versão rápida?",
        ]
        if weekend_listing:
            workflow, decision_maker = _weekend_workflow(lead, plan, portuguese=True)
            closing = [
                f"Pensei num fluxo de WhatsApp para {workflow}. Falo com quem gere {decision_maker}? Se fizer sentido, mostro um exemplo curto.",
                f"A ideia seria usar o WhatsApp para {workflow}. Quem gere {decision_maker} por aí? Posso mostrar uma versão curta.",
                f"Talvez vos ajude um fluxo de WhatsApp para {workflow}. Estou a falar com quem gere {decision_maker}? Mostro a ideia por aqui.",
                f"Preparei uma ideia de WhatsApp para {workflow}. Posso partilhá-la com quem gere {decision_maker}? É um exemplo curto.",
            ][closing_variant]
        elif lead.get("missing_booking") and "sin_reserva_online_visible" in evidence:
            workflow = _appointment_workflow(lead, portuguese=True)
            closing = (
                f"Pensei num fluxo de WhatsApp para {workflow}. "
                "Falo com quem gere o atendimento ou a agenda? Se fizer sentido, mostro um exemplo curto."
            )
        else:
            closing = closings[closing_variant]
        text = f"Olá.\n{observation}\n{closing}"
    else:
        benefit = _message_benefit(plan, portuguese=False)
        observations = {
            "unknown": [
                f"Encontré la ficha pública de {name} en {city} y estuve conociendo el negocio.",
                f"Estuve revisando cómo aparece {name} online en {city}.",
                f"Encontré la presencia pública de {name} en {city} y pensé una idea para enseñaros.",
                f"Estuve conociendo la presencia online de {name} en {city}.",
            ],
            "broken": [
                f"Al revisar la web oficial de {name}, me costó abrirla correctamente.",
                f"Probé la web oficial de {name} y la página no terminó de cargar.",
                f"Encontré la web oficial de {name}, pero no pude abrirla de forma estable.",
                f"Al abrir la web oficial de {name}, la experiencia quedó bloqueada durante la carga.",
            ],
            "needs_refresh": [
                f"Al revisar la web de {name}, vi una mejora concreta para la experiencia móvil.",
                f"Analicé la web de {name} y encontré una oportunidad sencilla para hacerla más directa.",
                f"En la web de {name}, detecté un punto práctico que puede facilitar la navegación móvil.",
                f"Vi la web de {name} y se me ocurrió una forma de simplificar la experiencia del cliente.",
            ],
            "none": [
                f"Buscando {name} en {city}, no encontré una web oficial fácil de localizar.",
                f"Encontré la ficha de {name} en {city}, pero no una web oficial claramente visible.",
                f"Busqué la presencia oficial de {name} en {city} y la web no apareció de forma clara.",
                f"Al buscar {name} en {city}, me resultó difícil localizar una web oficial.",
            ],
        }
        evidence = set(lead.get("evidence") or [])
        weekend_listing = {
            "ficha_publica_verificada",
            "horario_sabado_publicado",
        } <= evidence or {
            "ficha_publica_verificada",
            "horario_domingo_publicado",
        } <= evidence
        if weekend_listing:
            day = "sábado" if "horario_sabado_publicado" in evidence else "domingo"
            observation = [
                f"Encontré la ficha pública de {name} en {city} y vi el horario publicado para el {day}.",
                f"Al consultar la ficha pública de {name} en {city}, me fijé en el horario del {day}.",
                f"Vi en la ficha pública de {name} en {city} que tenéis horario publicado el {day}.",
                f"Estuve viendo la ficha pública de {name} en {city} y vi que atendéis el {day}.",
            ][observation_variant]
        elif lead.get("missing_booking") and "sin_reserva_online_visible" in evidence:
            observation = (
                f"En la web oficial de {name} no encontré una opción visible para reservar o pedir cita online."
            )
        elif status == "needs_refresh" and "slow:True" in evidence:
            observation = f"Al abrir la web de {name}, tardó más de lo esperado en cargar."
        elif status == "needs_refresh" and "mobile:False" in evidence:
            observation = f"Al revisar la web de {name}, vi que la experiencia móvil puede simplificarse."
        elif status in {"unknown", "good", "excellent"}:
            observation = _niche_opener(name, city, niche, observation_variant, portuguese=False)
        else:
            observation = observations.get(status, observations["unknown"])[observation_variant]
        closings = [
            f"La idea sería {benefit}. Puedo preparar una nota breve adaptada al negocio. ¿Te la enseño por aquí?",
            f"He pensado una forma sencilla de {benefit}. Puedo mostrarte un mini flujo, sin compromiso. ¿Quieres verlo?",
            f"Sería una propuesta corta para {benefit}. Si quieres, preparo una preview específica. ¿Te la envío por aquí?",
            f"Tengo una idea para {benefit}, sin complicar el proceso. ¿Quieres que te enseñe una versión rápida?",
        ]
        if weekend_listing:
            workflow, decision_maker = _weekend_workflow(lead, plan, portuguese=False)
            closing = [
                f"He pensado un flujo de WhatsApp para {workflow}. ¿Hablo con quien lleva {decision_maker}? Si encaja, te enseño un ejemplo corto.",
                f"La idea sería usar WhatsApp para {workflow}. ¿Quién lleva {decision_maker}? Puedo enseñarte una versión breve.",
                f"Quizá os ayude un flujo de WhatsApp para {workflow}. ¿Estoy hablando con quien lleva {decision_maker}? Te muestro la idea por aquí.",
                f"Preparé una idea de WhatsApp para {workflow}. ¿Puedo compartirla con quien lleva {decision_maker}? Es un ejemplo corto.",
            ][closing_variant]
        elif lead.get("missing_booking") and "sin_reserva_online_visible" in evidence:
            workflow = _appointment_workflow(lead, portuguese=False)
            closing = (
                f"He pensado un flujo de WhatsApp para {workflow}. "
                "¿Hablo con quien lleva la atención o la agenda? Si encaja, te enseño un ejemplo corto."
            )
        else:
            closing = closings[closing_variant]
        text = f"Hola.\n{observation}\n{closing}"

    text = message_guard.normalize_message(text)
    errors = message_guard.validate_message(text, lead)
    return {
        "texto": text,
        "motor": "deterministic_premium",
        "fallback": False,
        "quality_errors": errors,
        "fingerprint": message_guard.message_fingerprint(text, name),
    }


def _appointment_workflow(lead: dict, *, portuguese: bool) -> str:
    niche = str(lead.get("nicho") or "")
    if portuguese:
        return {
            "veterinaria": "responder dúvidas iniciais, recolher o motivo da consulta e sugerir horários",
            "clinica_medica": "recolher o motivo da consulta, responder dúvidas e sugerir horários",
            "gimnasio_academia": "explicar aulas e planos, perceber o objetivo e marcar uma visita",
            "barberia_peluqueria": "mostrar serviços, escolher profissional e sugerir horários",
            "estetica_belleza": "filtrar o tratamento pretendido e sugerir horários disponíveis",
            "tatuaje": "recolher a ideia, referências e disponibilidade antes de marcar",
        }.get(niche, "responder perguntas, qualificar o pedido e sugerir horários")
    return {
        "veterinaria": "responder dudas iniciales, recoger el motivo de consulta y proponer horarios",
        "clinica_medica": "recoger el motivo de consulta, responder dudas y proponer horarios",
        "gimnasio_academia": "explicar clases y planes, conocer el objetivo y agendar una visita",
        "barberia_peluqueria": "mostrar servicios, elegir profesional y proponer horarios",
        "estetica_belleza": "filtrar el tratamiento y proponer horarios disponibles",
        "tatuaje": "recoger la idea, referencias y disponibilidad antes de agendar",
    }.get(niche, "responder dudas, calificar la solicitud y proponer horarios")


def _weekend_workflow(lead: dict, plan: dict, *, portuguese: bool) -> tuple[str, str]:
    niche = str(lead.get("nicho") or "")
    service_key = str(plan.get("service_key") or "")
    if portuguese:
        if niche == "hotel_alojamiento":
            return "responder dúvidas sobre disponibilidade e estadia e encaminhar a reserva", "as reservas"
        if niche == "inmobiliaria_premium":
            return "filtrar o imóvel pretendido, perceber requisitos e preparar uma visita", "a área comercial"
        if service_key == "ecommerce_ventas":
            return "responder dúvidas de produto, confirmar stock e facilitar a compra", "as vendas"
        if service_key == "bot_prospeccion":
            return "encontrar oportunidades e deixar contactos prontos para abordar", "a área comercial"
        if service_key == "bot_llamadas_agenda":
            return "filtrar chamadas, recolher o pedido e preparar o próximo passo", "o atendimento"
        if niche in APPOINTMENT_NICHES:
            return _appointment_workflow(lead, portuguese=True), "o atendimento ou a agenda"
        return "responder perguntas, filtrar pedidos e encaminhar cada contacto", "o atendimento comercial"
    if service_key == "ecommerce_ventas":
        return "responder dudas de producto, confirmar stock y facilitar la compra", "las ventas"
    if niche == "hotel_alojamiento":
        return "responder dudas de disponibilidad y estancia y dirigir la reserva", "las reservas"
    if niche == "inmobiliaria_premium":
        return "filtrar el inmueble, conocer requisitos y preparar una visita", "el área comercial"
    if service_key == "bot_prospeccion":
        return "encontrar oportunidades y dejar contactos listos para abordar", "el área comercial"
    if service_key == "bot_llamadas_agenda":
        return "filtrar llamadas, recoger la solicitud y preparar el siguiente paso", "la atención"
    if niche in APPOINTMENT_NICHES:
        return _appointment_workflow(lead, portuguese=False), "la atención o la agenda"
    return "responder dudas, filtrar solicitudes y dirigir cada contacto", "la atención comercial"


def generate_premium_message(lead: dict) -> dict:
    gemini = {"error": "generation_failed"}
    for _attempt in range(3):
        gemini = message_strategy.generate_with_gemini(lead, "whatsapp")
        if gemini.get("ok"):
            text = gemini["text"]
            return {
                "texto": text,
                "motor": message_strategy.engine_label(gemini),
                "fallback": False,
                "quality_errors": [],
                "fingerprint": gemini.get("fingerprint")
                or message_guard.message_fingerprint(text, lead.get("nombre", "")),
            }
    return {
        "texto": "",
        "motor": "rechazado:gemini",
        "fallback": True,
        "quality_errors": [f"gemini_requerido:{gemini.get('error', 'generation_failed')}"],
        "fingerprint": "",
    }


def generate_messages_parallel(
    leads: list[dict],
    max_workers: int = 1,
    pace_seconds: float = 1.0,
) -> list[dict]:
    """Generate independent messages concurrently while preserving lead order."""
    if not leads:
        return []
    if max_workers == 1:
        results = []
        for index, lead in enumerate(leads):
            if index and pace_seconds:
                time.sleep(pace_seconds)
            try:
                results.append(generate_premium_message(lead))
            except Exception as error:
                results.append(
                    {
                        "texto": "",
                        "motor": "error_generacion",
                        "fallback": True,
                        "quality_errors": ["generacion_excepcion"],
                        "generation_error": str(error)[:160],
                        "fingerprint": "",
                    }
                )
        return results
    results: list[dict | None] = [None] * len(leads)
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(generate_premium_message, lead): index
            for index, lead in enumerate(leads)
        }
        for future in concurrent.futures.as_completed(futures):
            index = futures[future]
            try:
                results[index] = future.result()
            except Exception as error:
                results[index] = {
                    "texto": "",
                    "motor": "error_generacion",
                    "fallback": True,
                    "quality_errors": ["generacion_excepcion"],
                    "generation_error": str(error)[:160],
                    "fingerprint": "",
                }
    return [item for item in results if item is not None]


def build_batch(
    leads: list[dict],
    objective: int = 25,
    minimum: int = 20,
    reserve_size: int = 25,
    max_verify: int = 140,
    learning_adjustments: dict[str, int] | None = None,
) -> tuple[list[dict], list[dict]]:
    contacted = load_contacted()
    initial = []
    early_rejected = []
    for lead in sorted(leads, key=preliminary_rank, reverse=True):
        if diagnose_offer(lead).get("diagnosis_service_key") == "no_target":
            early_rejected.append({**lead, "rechazo": "lead_excluido_no_target"})
            continue
        phone = normalize_phone(lead.get("telefono") or lead.get("telefono_visible"))
        if not phone or not is_mobile_es_pt(phone) or phone in contacted:
            early_rejected.append({**lead, "rechazo": "sin_movil_o_contactado"})
            continue
        lead["telefono"] = phone
        initial.append(lead)
        if len(initial) >= max_verify:
            break

    verified = verify_candidates_parallel(initial, contacted)
    unique, duplicate_rejections = deduplicate_leads(verified)
    unique.sort(
        key=lambda item: item.get(
            "commercial_priority_score",
            item.get("probability_score", 0),
        ),
        reverse=True,
    )

    approved = []
    rejected = early_rejected + duplicate_rejections
    fingerprints = set()
    eligible = []
    if learning_adjustments is None:
        learning_adjustments = service_learning_adjustments(CAMPAIGN_DB, REG_WA_RESP)
    for lead in unique:
        allow_daytime_recovery = (
            os.environ.get("ASTRONEXO_DAYTIME_RECOVERY", "0").strip() == "1"
        )
        if not allow_daytime_recovery and not open_for_outreach_date(lead):
            rejected.append({**lead, "rechazo": "cerrado_o_horario_no_confirmado"})
            continue
        if not eligible_for_whatsapp(lead):
            rejected.append({**lead, "rechazo": "no_elegible_whatsapp"})
            continue
        # Excluir no_target (restaurantes/excluidos) AQUÍ, antes de generar mensajes.
        # Si no, copan los mejores puestos del pool por score y luego su mensaje se
        # rechaza (no_target) -> desperdiciaban slots y dejaban la tanda en 0.
        if diagnose_offer(lead).get("diagnosis_service_key") == "no_target":
            rejected.append({**lead, "rechazo": "no_target"})
            continue
        evidence = set(lead.get("evidence") or [])
        strong_commercial_evidence = bool(
            evidence
            & {
                "web_caida", "web_mejorable", "web_sin_cta",
                "formularios_dispersos", "sin_web_oficial",
                "sin_reserva_online_visible", "catalogo_sin_checkout",
                "checkout_manual", "sin_flujo_whatsapp", "reserva_por_dm",
                "citas_manual", "prospeccion_manual",
            }
        )
        if (
            str(lead.get("web_status") or "unknown") in {"good", "excellent", "unknown"}
            and not lead.get("missing_booking")
            and not strong_commercial_evidence
        ):
            rejected.append({**lead, "rechazo": "sin_dolor_comercial_verificado"})
            continue
        lead = assess_closing_intent({**lead, "_channel": "whatsapp"})
        if not eligible_for_daily_outreach(lead, "whatsapp"):
            rejected.append(
                {
                    **lead,
                    "rechazo": "sin_intencion_cierre",
                    "closing_blocks": lead.get("closing_blocks", []),
                }
            )
            continue
        lead = apply_learning_adjustment(lead, learning_adjustments)
        eligible.append(lead)
    eligible.sort(
        key=lambda item: (
            item.get("learned_closing_score", item.get("closing_score", 0)),
            item.get("closing_score", 0),
            item.get("commercial_priority_score", 0),
            item.get("probability_score", 0),
        ),
        reverse=True,
    )

    pool_target = objective + max(0, reserve_size)

    # VERIFICACIÓN DE WHATSAPP (opcional, env ASTRONEXO_WA_VERIFY=1): antes de gastar
    # esfuerzo redactando, comprueba qué candidatos TIENEN WhatsApp de verdad (abre el
    # chat una vez, cachea) y descarta los que no. Así la tanda no se llena de números
    # sin WhatsApp (típico de restaurantes con fijo). Si la sesión no está, no bloquea.
    if os.environ.get("ASTRONEXO_WA_VERIFY", "0").strip() == "1" and eligible:
        try:
            import verificar_whatsapp as wv
            con, sin_wa = wv.filtrar_con_whatsapp(eligible)  # descarta sabidos-sin-WA (caché)
            for lead in sin_wa:
                rejected.append({**lead, "rechazo": "sin_cuenta_whatsapp"})
            top = con[: pool_target + 8]
            wv.verificar([l.get("telefono") for l in top], max_check=len(top))
            cache = wv.cargar_cache()
            verificados = []
            for lead in con:
                estado = wv.tiene_whatsapp_cache(lead.get("telefono"), cache)
                if estado is True:
                    verificados.append(lead)
                elif estado is False:
                    rejected.append({**lead, "rechazo": "sin_cuenta_whatsapp"})
                else:
                    verificados.append(lead)  # aún no comprobado (fuera del top) -> pasa
            eligible = verificados
        except Exception as error:
            eligible = eligible  # sin sesión / error -> seguimos sin bloquear

    message_candidates = eligible[: pool_target + 8]
    generated = generate_messages_parallel(message_candidates)
    for lead, message in zip(message_candidates, generated):
        if (
            message.get("fallback")
            or message.get("quality_errors")
            or not message.get("texto")
            or not message_strategy.approved_engine(message.get("motor"))
        ):
            rejected.append(
                {
                    **lead,
                    "rechazo": (
                        "mensaje_fallback"
                        if message.get("fallback")
                        else "mensaje_no_valido"
                    ),
                    "quality_errors": message.get("quality_errors", []),
                }
            )
            continue
        if message["fingerprint"] in fingerprints:
            rejected.append({**lead, "rechazo": "mensaje_repetido"})
            continue
        fingerprints.add(message["fingerprint"])
        approved.append(
            {
                **lead,
                "mensaje": message["texto"],
                "message_engine": message.get("motor"),
                "message_fingerprint": message["fingerprint"],
                "approved_at": datetime.now().isoformat(timespec="seconds"),
            }
        )
        if len(approved) >= pool_target:
            break

    if len(approved) < minimum:
        raise InsufficientQualifiedLeads(
            f"Solo {len(approved)} leads superaron verificación y mensaje; mínimo {minimum}."
        )
    return approved, rejected


def save_batch(
    approved: list[dict],
    rejected: list[dict],
    objective: int = 25,
    minimum: int = 20,
) -> tuple[Path, Path]:
    TANDAS.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    batch_path = TANDAS / f"tanda_whatsapp_{today}.json"
    report_path = TANDAS / f"reporte_{today}.md"
    store = CampaignStore(CAMPAIGN_DB)
    try:
        campaign_id = store.get_or_create_campaign(
            today,
            target=objective,
            minimum=minimum,
        )
        for lead in approved:
            store.upsert_candidate(campaign_id, lead)
    finally:
        store.close()
    payload = {
        "date": today,
        "campaign_id": campaign_id,
        "objective": objective,
        "minimum": minimum,
        "reserve_count": max(0, len(approved) - objective),
        "approved_count": len(approved),
        "status": "approved",
        "leads": approved,
    }
    _atomic_json(batch_path, payload)
    report_path.write_text(_render_report(approved, rejected), encoding="utf-8")
    return batch_path, report_path


def _atomic_json(path: Path, data: dict) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def _render_report(approved: list[dict], rejected: list[dict]) -> str:
    lines = [
        f"# Tanda premium {date.today().isoformat()}",
        "",
        f"- Aprobados: {len(approved)}",
        f"- Rechazados: {len(rejected)}",
        "",
        "## Aprobados",
        "",
    ]
    for index, lead in enumerate(approved, 1):
        closing_score = lead.get("closing_score", lead.get("probability_score", "?"))
        closing_grade = lead.get("closing_grade", "?")
        service = lead.get("service_label") or lead.get("recommended_offer") or "servicio personalizado"
        pain = lead.get("commercial_pain") or lead.get("pain_point") or "dolor comercial por confirmar"
        closing_reasons = ", ".join(lead.get("closing_reasons", []) or [])
        score_reasons = ", ".join(lead.get("score_reasons", []) or [])
        lines.extend(
            [
                f"### {index}. {lead.get('nombre')} - cierre {closing_grade} ({closing_score}/100)",
                "",
                f"- Telefono: +{lead.get('telefono')}",
                f"- Ciudad: {lead.get('ciudad')}",
                f"- Ticket: {lead.get('ticket')}",
                f"- Web: {lead.get('web_status')} ({lead.get('web_url_verified') or 'sin URL confirmada'})",
                f"- Servicio: {service}",
                f"- Dolor: {pain}",
                f"- Motivos cierre: {closing_reasons or 'sin motivos de cierre'}",
                f"- Motivos scoring: {score_reasons or 'sin motivos de scoring'}",
                f"- Mensaje: {lead.get('mensaje')}",
                "",
            ]
        )
    return "\n".join(lines)


def _offer_label(value: str) -> str:
    return {
        "automatizacion_whatsapp": "automatización de WhatsApp",
        "menu_qr_web": "menú QR y web móvil",
        "renovacion_web": "renovación de web orientada a conversión",
        "web_nueva": "web nueva orientada a reservas/contactos",
        "reservas_y_conversion": "reservas directas y mejora de conversión",
        "auditoria_digital": "mejora concreta de presencia digital",
    }.get(value, "mejora concreta de presencia digital")


def _message_benefit(plan: dict, *, portuguese: bool = False) -> str:
    key = plan.get("service_key")
    if portuguese:
        return {
            "bot_prospeccion": "ter um bot que encontra oportunidades e deixa mensagens prontas para contactar",
            "whatsapp_agenda": "responder perguntas e fechar marcacoes por WhatsApp sem fazer tudo manualmente",
            "reservas_whatsapp": "responder duvidas repetidas e levar mais conversas a reservas",
            "ecommerce_ventas": "reduzir a friccao entre interesse, pergunta e compra",
            "bot_llamadas_agenda": "atender chamadas, filtrar pedidos e deixar marcacoes preparadas",
            "captacion_local": "unir a visibilidade local com uma landing propria que converte visitas em pedidos",
            "captacion_proyectos": "organizar a presenca digital para transformar visitas em pedidos de projeto",
            "captacion_digital": "transformar pesquisas em conversas claras com potenciais clientes",
            "seo_local": "melhorar a visibilidade local e transformá-la em mais contactos",
            "web_conversion": "transformar visitas e consultas em reservas ou pedidos mais claros",
            "business_app": "ordenar a operacao e o seguimento com um portal ou app propria",
            "automation_comercial": "automatizar respostas e transformar conversas em oportunidades",
            "automatizacion_comercial": "automatizar respostas e transformar conversas em oportunidades",
        }.get(key, _pt_offer(plan.get("benefit", "")))
    return {
        "bot_prospeccion": "tener un bot que encuentra oportunidades y deja mensajes listos para contactar",
        "whatsapp_agenda": "responder dudas y cerrar citas por WhatsApp sin hacerlo todo a mano",
        "reservas_whatsapp": "responder dudas repetidas y llevar mas conversaciones a reserva",
        "ecommerce_ventas": "quitar friccion entre interes, consulta y ventas",
        "bot_llamadas_agenda": "atender llamadas, filtrar solicitudes y dejar citas preparadas",
        "captacion_local": "unir tu visibilidad local con una landing propia que convierta visitas en consultas",
        "captacion_proyectos": "ordenar la presencia digital para convertir visitas en consultas de proyecto",
        "captacion_digital": "convertir busquedas en conversaciones claras con posibles clientes",
        "seo_local": "mejorar la visibilidad local y convertirla en mas contactos",
        "web_conversion": "transformar visitas y consultas en reservas o pedidos mas claros",
        "business_app": "ordenar la operacion y el seguimiento con un portal o app propia",
        "automation_comercial": "automatizar respuestas y convertir conversaciones en oportunidades",
        "automatizacion_comercial": "automatizar respuestas y convertir conversaciones en oportunidades",
    }.get(key, plan.get("benefit", "convertir mas conversaciones en oportunidades"))


def _pt_offer(value: str) -> str:
    return (
        str(value)
        .replace("responde dudas, filtra interesados y agenda", "responder perguntas, filtrar interessados e agendar")
        .replace("responde preguntas frecuentes y empuja a reserva directa", "responder perguntas frequentes e facilitar reservas diretas")
        .replace("ventas medibles", "vendas mensuraveis")
        .replace("conversaciones", "conversas")
        .replace("clientes", "clientes")
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--objetivo", type=int, default=25)
    parser.add_argument("--minimo", type=int, default=20)
    parser.add_argument("--reservas", type=int, default=25)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--max-verify", type=int, default=140)
    args = parser.parse_args(argv)

    try:
        approved, rejected = build_batch(
            load_source(args.source),
            objective=args.objetivo,
            minimum=args.minimo,
            reserve_size=args.reservas,
            max_verify=args.max_verify,
        )
    except InsufficientQualifiedLeads as error:
        print(f"[BLOQUEADO] {error}")
        return 2
    batch_path, report_path = save_batch(
        approved,
        rejected,
        objective=args.objetivo,
        minimum=args.minimo,
    )
    print(f"TANDA APROBADA: {len(approved)}")
    print(batch_path)
    print(report_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
