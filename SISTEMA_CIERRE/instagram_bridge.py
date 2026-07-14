# -*- coding: utf-8 -*-
"""Puente WhatsApp/email -> Instagram (AuraMarketer).

Toma la tanda aprobada del día (mismos leads, misma personalización por servicio)
y vuelca a la cola del bot de Instagram (dm_queue.json) SOLO los leads que tienen
un handle de Instagram. Mantiene su propio registro de enviados para no repetir, y
aplica un tope conservador (el riesgo de bloqueo de Instagram es alto).

NO envía nada por sí mismo: solo construye la cola. El envío real lo hace el bot
de AuraMarketer (`node send_dms.js <n>`), que el orquestador dispara aparte.

Uso CLI (diagnóstico, sin enviar):
    python instagram_bridge.py --construir --tope 10
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import date
from pathlib import Path

from instagram_research import build_evidence, build_instagram_dm
import message_strategy
from local_paths import AURA_SERVER
from service_intelligence import diagnose_offer

AQUI = Path(__file__).resolve().parent
TANDAS = AQUI / "tandas"
ENVIADOS_IG = AQUI / "enviados_instagram.json"
# Cola del bot de Instagram (AuraMarketer). Configurable por si cambia de sitio.
DM_QUEUE = AURA_SERVER / "dm_queue.json"
SERVER_SENT_DMS = AURA_SERVER / "sent_dms.json"

TOPE_IG_DEFECTO = 10  # conservador: Instagram banea rápido el envío masivo


def _norm_handle(value: str) -> str:
    """Normaliza un handle de Instagram: quita URL, @, espacios y querystrings."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    # admite https://instagram.com/usuario/?hl=es, @usuario, usuario
    match = re.search(r"instagram\.com/([^/?#\s]+)", raw, re.I)
    if match:
        raw = match.group(1)
    raw = raw.lstrip("@").strip().strip("/")
    raw = raw.split("?")[0].split("/")[0]
    # un handle válido de IG: letras, números, punto y guion bajo
    if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", raw or ""):
        return ""
    bloqueados = {"p", "reel", "reels", "explore", "stories", "tv", "accounts"}
    if raw.lower() in bloqueados:
        return ""
    return raw.lower()


def _lead_handle(lead: dict) -> str:
    for campo in ("instagram", "instagram_handle", "ig", "instagram_url"):
        h = _norm_handle(lead.get(campo, ""))
        if h:
            return h
    return ""


def load_batch(today: str | None = None) -> list[dict]:
    today = today or date.today().isoformat()
    path = TANDAS / f"tanda_whatsapp_{today}.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    leads = data.get("leads") if isinstance(data, dict) else data
    return [l for l in (leads or []) if isinstance(l, dict)]


def load_sent_handles() -> set[str]:
    sent: set[str] = set()
    if not ENVIADOS_IG.exists():
        data = {}
    else:
        try:
            data = json.loads(ENVIADOS_IG.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    sent.update(str(k).lower() for k in (data.get("enviados") or {}).keys())
    try:
        server_data = json.loads(SERVER_SENT_DMS.read_text(encoding="utf-8"))
        sent.update(str(k).lower() for k in (server_data.get("enviados") or {}).keys())
    except Exception:
        pass
    return sent


def build_queue(
    leads: list[dict],
    *,
    already_sent: set[str],
    cap: int = TOPE_IG_DEFECTO,
) -> list[dict]:
    """Construye la cola de DMs [{username, message}] con dedup y tope.

    Pura: no escribe ni envía. Devuelve la lista lista para `dm_queue.json`.
    """
    queue: list[dict] = []
    seen: set[str] = set()
    for lead in leads:
        if len(queue) >= cap:
            break
        handle = _lead_handle(lead)
        message = str(lead.get("mensaje") or lead.get("message") or "").strip()
        engine = str(lead.get("message_engine") or "").lower()
        if not handle or not message:
            continue
        if not message_strategy.approved_engine(engine):
            continue
        if handle in already_sent or handle in seen:
            continue
        seen.add(handle)
        queue.append({"username": handle, "message": message})
    return queue


def write_queue(queue: list[dict]) -> Path:
    DM_QUEUE.parent.mkdir(parents=True, exist_ok=True)
    tmp = DM_QUEUE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(queue, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(DM_QUEUE)
    return DM_QUEUE


def aura_ready() -> bool:
    """¿Está disponible el bot de Instagram para enviar de verdad?"""
    return (AURA_SERVER / "send_dms.js").exists()


# --------------------------------------------------------------------------
# PROSPECTOS IG -> LEAD -> MENSAJE PERSONALIZADO
# El scraper de AuraMarketer devuelve {u, meta, header, hasExternalLink}.
# Convertimos cada prospecto en un lead que el MISMO motor de mensajes entiende,
# infiriendo el nicho desde la bio (verdadero: si la bio dice "joalharia" es joyería)
# para que cada DM lleve el servicio correcto y suene a persona, no a plantilla.
# --------------------------------------------------------------------------
SCRAPE_PROSPECTS = AURA_SERVER / "scrape_prospects.js"

# bio/keyword -> nicho que el diagnóstico y el scoring entienden.
_NICHE_KEYWORDS = [
    ("joyeria", ("joalharia", "joyeria", "joia", "joya", "jewel", "ourivesaria")),
    ("moda", ("moda", "boutique", "fashion", "roupa", "ropa", "atelier", "costura")),
    ("ecommerce_tienda", ("loja online", "tienda online", "shop", "store", "ecommerce", "envios", "envíos", "encomendas")),
    ("estetica_belleza", ("estetica", "estética", "belleza", "beleza", "unhas", "uñas", "nails", "spa", "depilacao", "depilación")),
    ("barberia_peluqueria", ("barbearia", "barberia", "barber", "cabeleireiro", "peluqueria", "peluquería", "hair", "salao", "salão")),
    ("clinica_medica", ("clinica", "clínica", "dental", "dentista", "fisio", "saude", "salud", "medic")),
    ("veterinaria", ("veterinaria", "veterinária", "vet ", "petcare", "animais", "mascotas")),
    ("gimnasio_academia", ("gym", "ginasio", "ginásio", "gimnasio", "fitness", "crossfit", "academia", "pilates", "yoga")),
    ("hotel_alojamiento", ("hotel", "alojamento", "alojamiento", "guesthouse", "hostel", "turismo", "alojamento local")),
    ("inmobiliaria_premium", ("imobiliaria", "imobiliária", "inmobiliaria", "real estate", "imoveis", "imóveis", "inmuebles")),
    ("fotografia_pro", ("fotografia", "fotografía", "photo", "fotograf")),
    ("interiorismo_decoracion", ("interiores", "interiorismo", "decoracao", "decoración", "design de interiores")),
    ("mueble_cocina", ("moveis", "móveis", "muebles", "cozinha", "cocina", "carpintaria", "marcenaria")),
    ("arquitectura", ("arquitetura", "arquitectura", "architect")),
    ("agencia_marketing", ("marketing", "agencia", "agência", "social media", "publicidade", "publicidad")),
    ("restaurante", ("restaurante", "restaurant", "tasca", "marisqueira", "cozinha tradicional", "petiscos", "food")),
]


def infer_niche(text: str) -> str:
    t = " " + str(text or "").lower() + " "
    for niche, keys in _NICHE_KEYWORDS:
        if any(k in t for k in keys):
            return niche
    return ""


def _display_name(prospect: dict) -> str:
    """Nombre legible del negocio: del header/bio si se ve, si no, del handle."""
    header = str(prospect.get("header") or "")
    first = header.split("|")[0].strip()
    if 2 <= len(first) <= 40 and not first.lower().startswith(("http", "@")):
        return first[:40]
    handle = str(prospect.get("u") or prospect.get("username") or "").strip()
    pretty = re.sub(r"[._]+", " ", handle).strip().title()
    return pretty or "este negócio"


def _detect_language(text: str) -> str:
    t = str(text or "").lower()
    pt = sum(t.count(w) for w in (" e ", "ção", "ões", "vos", "nós", "obrigad", "reserva", "marcaç"))
    es = sum(t.count(w) for w in (" y ", "ción", "ñ", "reserva", "gracias", "vosotros"))
    return "espanol" if es > pt else "portugues"


def prospect_to_lead(prospect: dict) -> dict:
    """Mapea un prospecto de Instagram a un lead que el motor de mensajes entiende."""
    handle = _norm_handle(prospect.get("u") or prospect.get("username") or "")
    bio = f"{prospect.get('meta', '')} {prospect.get('header', '')}"
    niche = infer_niche(bio)
    # Con link externo asumimos web (good) -> NUNCA decimos "no tienes web".
    # Sin link, 'unknown' (no afirmamos nada falso).
    web_status = "good" if prospect.get("hasExternalLink") else "unknown"
    idioma = _detect_language(bio)
    # Zona neutra COHERENTE con el idioma: sin ciudad real, el motor caería en
    # "vuestra zona" (español) y rompería los mensajes en portugués. El handle de IG
    # rara vez trae ciudad; usamos país por idioma para no mezclar idiomas.
    if idioma == "espanol":
        ciudad, country = "España", "ES"
    else:
        ciudad, country = "Portugal", "PT"
    research = build_evidence(prospect)
    return {
        "nombre": _display_name(prospect),
        "instagram": handle,
        "nicho": niche,
        "web_status": web_status,
        "idioma": idioma,
        "ciudad": ciudad,
        "evidence": research["observed_evidence"],
        "profile_clue": research["profile_clue"],
        "research_completeness": research["research_completeness"],
        "research_source": research["source"],
        "country": country,
        "ticket": "medio",
        "probability_score": 50,
    }


def build_queue_from_prospects(
    prospects: list[dict],
    *,
    already_sent: set[str],
    cap: int = TOPE_IG_DEFECTO,
) -> list[dict]:
    """Convierte prospectos IG en cola [{username, message}] personalizada."""
    queue: list[dict] = []
    seen: set[str] = set()
    for prospect in prospects:
        if len(queue) >= cap:
            break
        lead = prospect_to_lead(prospect)
        handle = lead["instagram"]
        if not handle or handle in already_sent or handle in seen:
            continue
        diagnosis = diagnose_offer(lead)
        if diagnosis.get("diagnosis_service_key") == "no_target":
            continue
        generated = message_strategy.generate_with_gemini(lead, "instagram")
        if not generated.get("ok"):
            continue
        text = generated["text"].strip()
        if not text:
            continue  # lead bloqueado (restaurante/no_target) o mensaje no válido
        seen.add(handle)
        queue.append({
            "username": handle,
            "message": text,
            "message_engine": message_strategy.engine_label(generated),
            "profile_clue": lead["profile_clue"],
            "evidence": lead["evidence"],
            "diagnosis": diagnosis,
            "research_source": lead["research_source"],
        })
    return queue


def scrape_prospects(seeds: list[str], timeout: int = 1800) -> list[dict]:
    """Lanza el scraper de AuraMarketer y devuelve [{u, meta, header, hasExternalLink}]."""
    if not SCRAPE_PROSPECTS.exists():
        return []
    r = subprocess.run(
        ["node", str(SCRAPE_PROSPECTS), *seeds],
        cwd=str(AURA_SERVER), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
    )
    salida = (r.stdout or "") + (r.stderr or "")
    marca = "PROSPECTS "
    idx = salida.find(marca)
    if idx < 0:
        return []
    try:
        data = json.loads(salida[idx + len(marca):])
    except Exception:
        return []
    return [p for p in data if isinstance(p, dict) and p.get("u") and not p.get("err")]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--construir", action="store_true", help="escribe dm_queue.json")
    parser.add_argument("--tope", type=int, default=TOPE_IG_DEFECTO)
    parser.add_argument("--fecha", type=str, default=None)
    parser.add_argument(
        "--scrape-seeds", type=str, default="",
        help="cuentas IG semilla separadas por coma; scrapea sus seguidores como prospectos",
    )
    args = parser.parse_args(argv)

    already = load_sent_handles()
    if args.scrape_seeds.strip():
        seeds = [s.strip() for s in args.scrape_seeds.split(",") if s.strip()]
        print(f"Scrapeando prospectos IG de las semillas: {seeds} ...")
        prospects = scrape_prospects(seeds)
        print(f"Prospectos obtenidos: {len(prospects)}")
        queue = build_queue_from_prospects(prospects, already_sent=already, cap=args.tope)
    else:
        leads = load_batch(args.fecha)
        con_ig = sum(1 for l in leads if _lead_handle(l))
        print(f"Leads en tanda: {len(leads)} | con Instagram: {con_ig}")
        queue = build_queue(leads, already_sent=already, cap=args.tope)
    print(f"En cola (tras dedup/tope {args.tope}): {len(queue)} | AuraMarketer listo: {aura_ready()}")
    if args.construir and queue:
        path = write_queue(queue)
        print(f"Cola escrita: {path}")
    elif args.construir:
        print("Nada que encolar.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
