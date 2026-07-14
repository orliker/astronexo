# -*- coding: utf-8 -*-
"""Generate a premium Instagram outreach Excel.

The output is manual-first: it prepares prospects and DMs, but it does not send
anything. Each row gets a specific commercial diagnosis instead of a generic
"website" pitch.
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from lead_scoring import score_lead
from lead_verifier import canonical_url, fetch_web
from local_paths import MOTOR
from service_intelligence import diagnose_offer


AQUI = Path(__file__).resolve().parent
TANDAS = AQUI / "tandas"
DEFAULT_SOURCES = [
    MOTOR / "cola_leads.json",
    MOTOR / "leads_candidates_fresh.json",
    MOTOR / "leads.json",
]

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
    "mutua",
    "new balance",
    "nike",
    "ocaso",
    "primark",
    "pull&bear",
    "pull bear",
    "reale",
    "starbucks",
    "sunglass hut",
    "the north face",
    "union de mutuas",
    "unión de mutuas",
    "zara",
}

INSTAGRAM_SKIP_HANDLES = {
    "about",
    "accounts",
    "explore",
    "p",
    "reel",
    "reels",
    "stories",
}


def clean_handle(raw: object) -> str:
    value = str(raw or "").strip()
    if not value:
        return ""
    match = re.search(r"instagram\.com/([^/?#\s]+)", value, re.I)
    if match:
        value = match.group(1)
    value = value.lstrip("@").strip("/").strip()
    if re.fullmatch(r"[A-Za-z0-9._]{2,30}", value) and "instagram" not in value.lower():
        return value
    return ""


def discover_instagram_from_web(lead: dict, timeout: int = 5) -> str:
    url = canonical_url(lead.get("web") or lead.get("web_url_verified") or "")
    if not url:
        return ""
    try:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 AstroNexo-InstagramResearch/1.0"},
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            html = response.read(500_000).decode("utf-8", errors="replace")
    except Exception:
        return ""
    candidates: list[str] = []
    for match in re.finditer(r"instagram\.com/([A-Za-z0-9._]{2,30})", html, re.I):
        handle = clean_handle(match.group(1))
        if handle and handle.lower() not in INSTAGRAM_SKIP_HANDLES:
            candidates.append(handle)
    for handle in candidates:
        compact_name = re.sub(r"[^a-z0-9]", "", str(lead.get("nombre") or "").lower())
        compact_handle = re.sub(r"[^a-z0-9]", "", handle.lower())
        if compact_handle and (
            compact_handle in compact_name
            or any(token and token in compact_handle for token in compact_name.split())
            or len(candidates) == 1
        ):
            return handle
    return candidates[0] if candidates else ""


def load_sources(paths: list[Path]) -> list[dict]:
    leads: list[dict] = []
    for path in paths:
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("leads", [])
        if isinstance(data, list):
            leads.extend(dict(item) for item in data if isinstance(item, dict))
    return leads


def country(lead: dict) -> str:
    phone = re.sub(r"\D", "", str(lead.get("telefono") or lead.get("telefono_visible") or ""))
    location = " ".join(
        str(lead.get(key) or "").lower() for key in ("pais", "ubicacion", "ciudad")
    )
    if phone.startswith("351") or "portugal" in location:
        return "PT"
    return "ES"


def language(lead: dict) -> str:
    return "Portugues" if country(lead) == "PT" else "Espanol"


def looks_like_chain(lead: dict) -> bool:
    text = f"{lead.get('nombre', '')} {lead.get('web', '')}".lower()
    return any(term in text for term in EXCLUDED_NAME_TERMS)


def legacy_web_status(lead: dict) -> str:
    state = str(lead.get("web_status") or lead.get("web_estado") or "").lower()
    if state in {"none", "sin_web", "no_web"} or lead.get("tiene_web") is False:
        return "none"
    if state in {"broken", "caida", "error"}:
        return "broken"
    if state == "mejorable" or lead.get("web_lento") or lead.get("web_mobile") is False:
        return "needs_refresh"
    if state in {"ok", "good", "excellent"} or lead.get("tiene_web") is True:
        return "good"
    return "unknown"


def web_health(lead: dict, *, fetch_budget: list[int]) -> dict:
    url = canonical_url(lead.get("web") or lead.get("web_url_verified") or "")
    status = legacy_web_status(lead)
    if not url:
        return {
            "web_status": status,
            "web_url_verified": "",
            "web_health": "Sin web oficial verificada",
            "evidence": "sin_url_web",
        }
    if fetch_budget[0] <= 0:
        return {
            "web_status": status,
            "web_url_verified": url,
            "web_health": "Web detectada; no revalidada en esta tanda",
            "evidence": "url_existente",
        }
    fetch_budget[0] -= 1
    page = fetch_web(url, timeout=5)
    if not page.get("ok"):
        return {
            "web_status": "unknown",
            "web_url_verified": url,
            "web_health": "No cargo de forma estable en revision rapida",
            "evidence": f"web_error:{url}",
        }
    https = str(page.get("url") or url).startswith("https://")
    mobile = bool(page.get("mobile"))
    slow = bool(page.get("slow"))
    if https and mobile and not slow:
        status = "good"
        label = "Buena: HTTPS, responsive y carga estable"
    elif not mobile or slow:
        status = "needs_refresh"
        label = "Mejorable: revisar movil/velocidad"
    else:
        label = "Media: web activa, revisar conversion"
    return {
        "web_status": status,
        "web_url_verified": page.get("url") or url,
        "web_health": label,
        "evidence": f"title:{page.get('title', '')[:90]} | mobile:{mobile} | slow:{slow}",
    }


def money_leak(lead: dict, plan: dict) -> str:
    niche = str(lead.get("nicho") or "").lower()
    status = str(lead.get("web_status") or "unknown")
    if plan["service_key"] == "whatsapp_agenda":
        return "Consultas repetidas, citas sin cerrar y tiempo perdido respondiendo a mano."
    if plan["service_key"] == "reservas_whatsapp":
        return "Reservas que se pierden por respuesta lenta, llamadas ocupadas o dudas repetidas."
    if plan["service_key"] == "ecommerce_ventas":
        return "Producto visible, pero demasiada friccion entre interes, consulta y compra."
    if plan["service_key"] == "bot_llamadas_agenda":
        return "Llamadas y oportunidades que se enfrían cuando el equipo esta ocupado."
    if plan["service_key"] == "bot_prospeccion":
        return "Captacion dependiente de busquedas manuales, listas frias o suscripciones externas."
    if plan["service_key"] == "captacion_proyectos":
        return "Trabajo visual potente que no siempre se convierte en consultas de proyecto."
    if status in {"none", "broken"}:
        return "Demanda que llega desde Instagram/Google y no encuentra un camino claro para convertir."
    if niche == "restaurante":
        return "Gente que mira, pregunta y no reserva por falta de flujo directo."
    return "Conversaciones e interesados que se quedan sin filtrar, responder o agendar."


def cta_for(plan: dict) -> str:
    return {
        "whatsapp_agenda": "mini flujo de WhatsApp/agenda",
        "reservas_whatsapp": "mini flujo de reservas",
        "ecommerce_ventas": "mini propuesta de ventas",
        "bot_llamadas_agenda": "mini flujo de llamada y agenda",
        "bot_prospeccion": "demo corta del bot de prospeccion",
        "captacion_proyectos": "nota visual de captacion",
        "captacion_digital": "nota de captacion digital",
        "automatizacion_comercial": "nota breve de automatizacion",
    }.get(plan["service_key"], plan["cta_asset"])


def dm_message(lead: dict, plan: dict, leak: str) -> str:
    name = str(lead.get("nombre") or "vuestro negocio").strip()
    city = str(lead.get("ciudad") or lead.get("ubicacion") or "vuestra zona").split(",")[0]
    handle = "@" + str(lead.get("instagram_handle") or "").strip("@")
    niche = str(lead.get("nicho") or "").replace("_", " ")
    web_status = str(lead.get("web_status") or "unknown")
    web_angle = _web_angle(lead)
    niche_angle = _niche_angle(lead, plan)
    cta = cta_for(plan)
    if language(lead) == "Portugues":
        return _compact_dm(
            f"Ola, vi o {handle} de {name} em {city}. Parece um negocio de {niche} "
            f"com oportunidade concreta: {_pt(niche_angle)}. {_pt(web_angle)} "
            f"O dinheiro costuma perder-se aqui: {_pt(leak)} Posso preparar uma nota curta "
            f"({_pt(cta)}) e enviar por aqui, sem compromisso?"
        )
    if web_status in {"good", "excellent"}:
        close = "No te diria de rehacer la web; miraria el flujo que convierte Instagram en venta, reserva o cita."
    else:
        close = "La idea no es venderte algo generico, sino tapar ese punto donde se escapa dinero."
    return _compact_dm(
        f"Hola, vi {handle} de {name} en {city}. Por lo que se ve, sois un negocio de {niche} "
        f"con una oportunidad concreta: {niche_angle}. {web_angle} "
        f"El sangrado: {leak} {close} "
        f"Puedo prepararte una nota corta ({cta}) y enviartela por aqui, sin compromiso?"
    )


def _compact_dm(text: str, limit: int = 620) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    text = text.replace("Por lo que se ve, sois un negocio de ", "Sois de ")
    text = text.replace("con una oportunidad concreta: ", "y veo oportunidad: ")
    text = text.replace("La web parece activa, asi que el punto no es arreglarla sino convertir mejor la atencion que ya llega. ", "")
    text = text.replace("No te diria de rehacer la web; miraria el flujo que convierte Instagram en venta, reserva o cita. ", "")
    text = text.replace("La idea no es venderte algo generico, sino tapar ese punto donde se escapa dinero. ", "")
    if len(text) <= limit:
        return text
    match = re.search(r"Puedo prepararte", text)
    close = "Puedo prepararte una nota corta y enviartela por aqui, sin compromiso?"
    if match:
        text = text[: match.start()].rstrip() + " " + close
    if len(text) <= limit:
        return text
    return text[: max(0, limit - len(close) - 1)].rstrip(" .,;:") + " " + close


def _web_angle(lead: dict) -> str:
    status = str(lead.get("web_status") or "unknown")
    health = str(lead.get("web_health") or "")
    if status in {"none", "broken"}:
        return "Si alguien llega desde Instagram, el camino hasta pedir info o comprar no parece todo lo claro que podria."
    if status == "needs_refresh":
        return "La web existe, pero la experiencia parece mejorable en movil, velocidad o conversion."
    if status in {"good", "excellent"}:
        return "La web parece activa, asi que el punto no es arreglarla sino convertir mejor la atencion que ya llega."
    if "No cargo" in health:
        return "En una revision rapida la web no cargo estable; por eso miraria el flujo completo, no solo el diseno."
    return "No usaria la web como excusa; miraria como se pasa de interes en Instagram a conversacion real."


def _niche_angle(lead: dict, plan: dict) -> str:
    niche = str(lead.get("nicho") or "")
    if plan["service_key"] == "reservas_whatsapp":
        return "convertir visitas de Instagram en reservas y respuestas rapidas por WhatsApp"
    if plan["service_key"] == "whatsapp_agenda":
        return "responder dudas repetidas y cerrar citas sin depender de estar siempre pendiente"
    if plan["service_key"] == "ecommerce_ventas":
        if niche in {"joyeria", "mueble_cocina"}:
            return "convertir producto visual en consultas de compra mas cualificadas"
        return "hacer que quien descubre el producto por Instagram avance mas facil hacia compra o consulta"
    if plan["service_key"] == "bot_llamadas_agenda":
        return "atender llamadas o consultas cuando el equipo esta ocupado y dejar la oportunidad ordenada"
    if plan["service_key"] == "bot_prospeccion":
        return "tener una maquina propia que encuentre leads y prepare oportunidades sin listas manuales"
    if plan["service_key"] == "captacion_proyectos":
        return "convertir trabajos visuales en solicitudes de proyecto mejor filtradas"
    return plan["benefit"]


def _pt(value: str) -> str:
    text = str(value)
    replacements = (
        ("convertir visitas de Instagram en reservas y respuestas rapidas por WhatsApp",
         "transformar visitas do Instagram em reservas e respostas rapidas por WhatsApp"),
        ("responder dudas repetidas y cerrar citas sin depender de estar siempre pendiente",
         "responder perguntas repetidas e fechar marcacoes sem depender de estar sempre atento"),
        ("convertir producto visual en consultas de compra mas cualificadas",
         "transformar produto visual em pedidos de compra mais qualificados"),
        ("hacer que quien descubre el producto por Instagram avance mas facil hacia compra o consulta",
         "fazer com que quem descobre o produto no Instagram avance mais facilmente para compra ou pedido de informacao"),
        ("atender llamadas o consultas cuando el equipo esta ocupado y dejar la oportunidad ordenada",
         "atender chamadas ou pedidos quando a equipa esta ocupada e deixar a oportunidade organizada"),
        ("tener una maquina propia que encuentre leads y prepare oportunidades sin listas manuales",
         "ter uma maquina propria que encontra leads e prepara oportunidades sem listas manuais"),
        ("convertir trabajos visuales en solicitudes de proyecto mejor filtradas",
         "transformar trabalhos visuais em pedidos de projeto melhor filtrados"),
        ("un asistente de WhatsApp que responde dudas, filtra interesados y agenda",
         "um assistente de WhatsApp que responde perguntas, filtra interessados e agenda"),
        ("un flujo que responde preguntas frecuentes y empuja a reserva directa",
         "um fluxo que responde perguntas frequentes e leva a reserva direta"),
        ("una tienda o flujo de compra que convierte producto y escaparate en ventas medibles",
         "uma loja ou fluxo de compra que transforma produto e montra em vendas mensuraveis"),
        ("un asistente que atiende, filtra y deja la cita o el lead preparado",
         "um assistente que atende, filtra e deixa a marcacao ou o lead preparado"),
        ("un sistema que busca leads, filtra, prepara mensajes y deja oportunidades listas para contactar",
         "um sistema que procura leads, filtra, prepara mensagens e deixa oportunidades prontas para contactar"),
        ("una presencia premium pensada para captar proyectos, no solo verse bonita",
         "uma presenca premium pensada para captar projetos, nao apenas ficar bonita"),
        ("Consultas repetidas, citas sin cerrar y tiempo perdido respondiendo a mano.",
         "Perguntas repetidas, marcacoes por fechar e tempo perdido a responder manualmente."),
        ("Reservas que se pierden por respuesta lenta, llamadas ocupadas o dudas repetidas.",
         "Reservas perdidas por resposta lenta, chamadas ocupadas ou perguntas repetidas."),
        ("Producto visible, pero demasiada friccion entre interes, consulta y compra.",
         "Produto visivel, mas demasiada friccao entre interesse, pedido de informacao e compra."),
        ("Llamadas y oportunidades que se enfrían cuando el equipo esta ocupado.",
         "Chamadas e oportunidades que arrefecem quando a equipa esta ocupada."),
        ("Captacion dependiente de busquedas manuales, listas frias o suscripciones externas.",
         "Captacao dependente de pesquisas manuais, listas frias ou subscricoes externas."),
        ("Trabajo visual potente que no siempre se convierte en consultas de proyecto.",
         "Trabalho visual forte que nem sempre se transforma em pedidos de projeto."),
        ("Conversaciones e interesados que se quedan sin filtrar, responder o agendar.",
         "Conversas e interessados que ficam sem filtro, resposta ou agendamento."),
        ("Si alguien llega desde Instagram, el camino hasta pedir info o comprar no parece todo lo claro que podria.",
         "Se alguem chega pelo Instagram, o caminho ate pedir informacao ou comprar nao parece tao claro quanto podia."),
        ("La web existe, pero la experiencia parece mejorable en movil, velocidad o conversion.",
         "A web existe, mas a experiencia parece melhoravel em mobile, velocidade ou conversao."),
        ("La web parece activa, asi que el punto no es arreglarla sino convertir mejor la atencion que ya llega.",
         "A web parece ativa; o ponto nao e refaze-la, mas converter melhor a atencao que ja chega."),
        ("En una revision rapida la web no cargo estable; por eso miraria el flujo completo, no solo el diseno.",
         "Numa revisao rapida a web nao carregou estavel; por isso olharia para o fluxo completo, nao so para o design."),
        ("No usaria la web como excusa; miraria como se pasa de interes en Instagram a conversacion real.",
         "Nao usaria a web como desculpa; olharia para como se passa de interesse no Instagram a conversa real."),
        ("mini flujo de reservas", "mini fluxo de reservas"),
        ("mini propuesta de ventas", "mini proposta de vendas"),
        ("mini flujo de WhatsApp/agenda", "mini fluxo de WhatsApp/agenda"),
        ("mini flujo de llamada y agenda", "mini fluxo de chamada e agenda"),
        ("demo corta del bot de prospeccion", "demo curta do bot de prospeccao"),
        ("nota de captacion digital", "nota de captacao digital"),
        ("nota breve de automatizacion", "nota breve de automatizacao"),
        ("nota corta", "nota curta"),
    )
    for source, target in replacements:
        text = text.replace(source, target)
    return text


def load_excluded_handles(paths: list[Path]) -> set[str]:
    excluded: set[str] = set()
    for path in paths:
        if not path.exists() or path.suffix.lower() != ".xlsx":
            continue
        try:
            from openpyxl import load_workbook

            ws = load_workbook(path, read_only=True).active
            for row in ws.iter_rows(min_row=2, values_only=True):
                handle = clean_handle(row[2] if len(row) > 2 else "")
                if handle:
                    excluded.add(handle.lower())
        except Exception:
            continue
    return excluded


def prepare_prospects(
    limit: int,
    fetch_web_budget: int,
    *,
    exclude_handles: set[str] | None = None,
    discover_instagram_budget: int = 0,
) -> list[dict]:
    raw = load_sources(DEFAULT_SOURCES)
    seen: set[str] = set(exclude_handles or set())
    fetch_budget = [max(0, fetch_web_budget)]
    discover_budget = [max(0, discover_instagram_budget)]
    prospects: list[dict] = []
    for item in raw:
        handle = clean_handle(item.get("instagram"))
        if not handle and discover_budget[0] > 0:
            discover_budget[0] -= 1
            handle = discover_instagram_from_web(item)
        if not handle or handle.lower() in seen or looks_like_chain(item):
            continue
        seen.add(handle.lower())
        lead = dict(item)
        lead["instagram_handle"] = handle
        lead["country"] = country(lead)
        lead["idioma"] = language(lead)
        lead.update(web_health(lead, fetch_budget=fetch_budget))
        lead = score_lead(lead)
        plan = diagnose_offer(lead)
        leak = money_leak(lead, plan)
        lead["money_leak"] = leak
        lead["service_label"] = plan["service_label"]
        lead["service_key"] = plan["service_key"]
        lead["cta_asset"] = cta_for(plan)
        lead["instagram_dm"] = dm_message(lead, plan, leak)
        lead["instagram_url"] = f"https://instagram.com/{handle}"
        prospects.append(lead)
    prospects.sort(
        key=lambda lead: (
            1 if lead.get("country") == "ES" else 0,
            int(lead.get("commercial_priority_score", 0) or 0),
            int(lead.get("probability_score", 0) or 0),
        ),
        reverse=True,
    )
    return prospects[:limit]


def save_excel(prospects: list[dict], suffix: str = "") -> Path:
    TANDAS.mkdir(parents=True, exist_ok=True)
    suffix_part = f"_{suffix}" if suffix else ""
    out = TANDAS / f"instagram_prospectos_premium_{date.today().isoformat()}{suffix_part}.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Instagram Premium"
    headers = [
        "#",
        "Negocio",
        "Instagram",
        "Abrir perfil",
        "Ciudad",
        "Pais",
        "Nicho",
        "Prioridad",
        "Estado web",
        "Proteccion / salud web",
        "Sangrado de dinero",
        "Servicio personalizado",
        "CTA",
        "Mensaje Instagram",
        "Web",
        "Telefono",
        "Email",
        "Evidencia",
    ]
    ws.append(headers)
    header_fill = PatternFill("solid", fgColor="1F3864")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
    widths = [5, 28, 24, 36, 18, 8, 24, 10, 14, 34, 48, 40, 26, 72, 34, 18, 28, 48]
    for index, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(index)].width = width
    for index, lead in enumerate(prospects, 1):
        ws.append(
            [
                index,
                lead.get("nombre", ""),
                "@" + lead.get("instagram_handle", ""),
                lead.get("instagram_url", ""),
                lead.get("ciudad", ""),
                lead.get("country", ""),
                lead.get("nicho", ""),
                lead.get("commercial_priority_score", lead.get("probability_score", "")),
                lead.get("web_status", ""),
                lead.get("web_health", ""),
                lead.get("money_leak", ""),
                lead.get("service_label", ""),
                lead.get("cta_asset", ""),
                lead.get("instagram_dm", ""),
                lead.get("web_url_verified") or lead.get("web", ""),
                lead.get("telefono", ""),
                lead.get("email", ""),
                lead.get("evidence", ""),
            ]
        )
        row = ws[index + 1]
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(row=index + 1, column=4).hyperlink = lead.get("instagram_url", "")
        ws.cell(row=index + 1, column=4).style = "Hyperlink"
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(out)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--fetch-web-budget", type=int, default=70)
    parser.add_argument("--discover-instagram-budget", type=int, default=0)
    parser.add_argument("--exclude-xlsx", action="append", type=Path, default=[])
    parser.add_argument("--suffix", default="")
    args = parser.parse_args(argv)
    exclude_handles = load_excluded_handles(args.exclude_xlsx)
    prospects = prepare_prospects(
        args.limit,
        args.fetch_web_budget,
        exclude_handles=exclude_handles,
        discover_instagram_budget=args.discover_instagram_budget,
    )
    if len(prospects) < args.limit:
        print(f"AVISO: solo hay {len(prospects)} handles unicos validos.")
    out = save_excel(prospects, suffix=args.suffix)
    print(f"INSTAGRAM_PROSPECTOS: {len(prospects)}")
    print(out)
    return 0 if prospects else 2


if __name__ == "__main__":
    raise SystemExit(main())
