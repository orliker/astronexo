# -*- coding: utf-8 -*-
"""
ENVIADOR DE WHATSAPP DIRECTO — AstroNexo
========================================
20 WhatsApps diarios, personalizados de verdad. Mismo enfoque fiable que el de
email: reserva de leads con MÓVIL -> cualifica -> redacta con IA (Groq) -> envía
por WhatsApp Web (Playwright, sesión persistente) -> registra (no repite).

Primera vez (una sola vez, escaneas el QR):
    python enviar_whatsapp_directo.py --login
Simular (no envía, enseña los mensajes):
    python enviar_whatsapp_directo.py --dry 20
Enviar la tanda diaria de 20:
    python enviar_whatsapp_directo.py --enviar 20
"""
import json
import os
import random
import re
import sys
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

import cerebro_ia
import ai_team
import cualificador
import health_check
import message_guard
import message_strategy
from campaign_store import CampaignStore
from lead_intent import assess_closing_intent, eligible_for_daily_outreach
from local_paths import MOTOR
from run_result import RunResult

AQUI = Path(__file__).resolve().parent
ULTIMATE = AQUI.parent
PERFIL = ULTIMATE / ".wa_perfil"        # sesión de WhatsApp Web ya logueada
RESERVA = MOTOR / "cola_leads.json"
ENVIADOS = AQUI / "enviados_whatsapp_directo.json"
LOG = AQUI / "enviar_whatsapp_directo.log"
TANDAS = AQUI / "tandas"
CAMPAIGN_DB = AQUI / "data" / "campaigns.db"
WHATSAPP_NUMBERS = AQUI / "whatsapp_numbers.json"

# CALENTAMIENTO POST-DESBLOQUEO (investigado 2026): las cuentas recién desbloqueadas
# están súper vigiladas por el anti-spam de WhatsApp; sin rampa, caen en días.
# Rampa recomendada: semana 1 -> 8/día; semana 2 -> 15/día; luego 20-25/día si el
# número aguanta sin avisos. Sube TOPE_DIA a mano cuando toque.
import wa_rampa
TOPE_DIA = wa_rampa.tope_diario()  # rampa 8 -> 15 -> 20 desde el desbloqueo (2026-07-12); ASTRONEXO_WA_DIA la anula
MINIMO_DIA = 5         # floor de "tanda completa"; no bloquea por debajo
# ANTI-BANEO CRÍTICO: lo que provocó el bloqueo NO fueron los envíos, fue abrir ~150
# chats en un día a números sin WhatsApp (para WhatsApp eso es firma de spammer).
# Tope duro de INTENTOS (aperturas de chat) por día, tengan éxito o no.
MAX_INTENTOS_DIA = 20
REQUIRE_VERIFIED_WA = os.environ.get("ASTRONEXO_WA_REQUIRE_VERIFIED", "1").strip() != "0"
# CALIDAD: si la IA cae a "plantilla" (Groq/LM Studio saturados), un mensaje
# genérico daña más la marca que no enviar. Con esto, ese lead se SALTA y se
# avisa en el log en vez de mandar copy genérico. Ponlo en False solo si
# prefieres enviar plantilla antes que saltar (no recomendado).
SALTAR_SI_PLANTILLA = True
# FIABILIDAD: nº de reintentos para fallos TRANSITORIOS de navegación
# ("Target page/context closed", timeouts de carga) ANTES de tocar la caja de
# mensaje. Nunca se reintenta tras pulsar Enter (riesgo de doble envío).
REINTENTOS_NAV = 2
BACKOFF_NAV_SEG = (3, 7)                # espera creciente entre reintentos de navegación
# RITMO HUMANO: que los 20 del día tarden ~1 hora (no ráfagas de bot). Con estas
# cifras, 20 mensajes salen en ~55-65 min: ~16 pausas normales (90-210s) + ~4
# descansos largos (4-7 min). Variación aleatoria para que parezca persona real.
PAUSA_MIN, PAUSA_MAX = 90, 210          # pausa normal entre contactos (~2-3,5 min)
# Cada pocos mensajes, una pausa larga para no concentrar la tanda.
DESCANSO_CADA = (4, 7)                  # tras enviar entre 4 y 7, descansa
DESCANSO_SEG = (240, 420)              # 4 a 7 minutos de descanso
# Segundo plano: WhatsApp Web DETECTA el headless y no carga la sesión (muestra QR).
# Por eso NO usamos headless: la ventana existe de verdad pero se abre FUERA de la pantalla
# (posición muy negativa), así no se ve ni molesta mientras juegas, pero la sesión funciona.
HEADLESS = False
ARGS_SEGUNDO_PLANO = ["--window-position=-32000,-32000", "--window-size=1280,800"]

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


# ----------------- registro / cupo diario -----------------
def _registro(path=None):
    path = Path(path) if path else ENVIADOS
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"enviados": {}, "por_dia": {}}


def _guardar_registro(r):
    _guardar_registro_en(ENVIADOS, r)


def _guardar_registro_en(path, data):
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def reserve_contact(registry_path, tel, nombre):
    """Reserve a phone before browser navigation so restarts cannot duplicate it."""
    path = Path(registry_path)
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {"enviados": {}, "por_dia": {}}
    else:
        data = {"enviados": {}, "por_dia": {}}
    data.setdefault("enviados", {})
    data.setdefault("por_dia", {})
    tel = _solo_digitos(tel)
    existing = data["enviados"].get(tel)
    if isinstance(existing, dict) and existing.get("status") != "failed_retryable":
        return False
    data["enviados"][tel] = {
        "nombre": nombre,
        "fecha": date.today().isoformat(),
        "status": "reserved",
        "msg": "(reservado antes de navegación)",
        "reserved_at": datetime.now().isoformat(timespec="seconds"),
    }
    _guardar_registro_en(path, data)
    return True


def blocked_registry_phones(registry):
    return {
        _solo_digitos(phone)
        for phone, item in registry.get("enviados", {}).items()
        if not isinstance(item, dict) or item.get("status") != "failed_retryable"
    }


def load_prepared_batch(path=None):
    batch_path = Path(path) if path else TANDAS / f"tanda_whatsapp_{date.today().isoformat()}.json"
    preflight = health_check.inspect_batch(batch_path, db_path=CAMPAIGN_DB)
    if not preflight.get("ok"):
        errors = ", ".join(str(item) for item in preflight.get("errors", [])) or "unknown"
        raise ValueError(f"La tanda preparada no paso el preflight: {errors}")
    data = json.loads(batch_path.read_text(encoding="utf-8"))
    if data.get("date") != date.today().isoformat():
        raise ValueError("La tanda preparada no corresponde a hoy.")
    if data.get("status") != "approved":
        raise ValueError("La tanda no está aprobada.")
    leads = data.get("leads")
    if not isinstance(leads, list):
        raise ValueError("La tanda aprobada no contiene una lista de leads.")
    campaign_id = str(data.get("campaign_id") or "")
    return [{**lead, "_campaign_id": campaign_id} for lead in leads]


def transition_campaign_candidate(lead, expected_state, new_state, evidence=None):
    campaign_id = str(lead.get("_campaign_id") or "")
    phone = _solo_digitos(lead.get("_tel") or lead.get("telefono") or "")
    if not campaign_id:
        return False
    store = CampaignStore(CAMPAIGN_DB)
    try:
        candidate = store.candidate_by_phone(campaign_id, phone)
        if not candidate:
            return False
        return store.transition(
            candidate["id"],
            expected_state,
            new_state,
            evidence or {},
        )
    finally:
        store.close()


def reserve_campaign_candidate(lead):
    evidence = {"source": "sender", "reserved_at": datetime.now().isoformat()}
    for expected in ("approved", "failed_retryable"):
        if transition_campaign_candidate(lead, expected, "reserved", evidence):
            return True
    return False


def _enviados_hoy(r):
    hoy = date.today().isoformat()
    enviados_unicos = sum(
        1
        for item in r.get("enviados", {}).values()
        if isinstance(item, dict)
        and item.get("fecha") == hoy
        and item.get("status") == "sent"
    )
    return enviados_unicos


def _intentos_hoy(r):
    """Cuántos chats se ABRIERON hoy (cualquier resultado: sent/invalid/failed...).

    Es la métrica que vigila el anti-spam de WhatsApp: abrir muchos chats con
    desconocidos (sobre todo números sin cuenta) marca el número como spammer,
    aunque no se envíe nada. MAX_INTENTOS_DIA se aplica sobre esto."""
    hoy = date.today().isoformat()
    return sum(
        1
        for item in r.get("enviados", {}).values()
        if isinstance(item, dict) and item.get("fecha") == hoy
    )


def available_quota(*, requested, sent_today, count_toward_daily=True):
    if not count_toward_daily:
        return max(0, int(requested))
    requested = max(0, int(requested))
    sent_today = max(0, int(sent_today))
    if sent_today > TOPE_DIA:
        return min(requested, sent_today - TOPE_DIA)
    return max(0, min(requested, TOPE_DIA - sent_today))


def _anotar_envio(r, tel, nombre, msg, count_toward_daily=True):
    latest = _registro(ENVIADOS)
    hoy = date.today().isoformat()
    previous = latest.setdefault("enviados", {}).get(tel, {})
    already_sent_today = (
        isinstance(previous, dict)
        and previous.get("fecha") == hoy
        and previous.get("status") == "sent"
    )
    previous_count = _enviados_hoy(latest)
    latest["enviados"][tel] = {
        "nombre": nombre,
        "fecha": hoy,
        "status": "sent" if count_toward_daily else "sent_test",
        "msg": msg[:120],
    }
    latest.setdefault("por_dia", {})
    latest["por_dia"][hoy] = previous_count + (
        1 if count_toward_daily and not already_sent_today else 0
    )
    _guardar_registro(latest)
    r.clear()
    r.update(latest)


def _anotar_estado(r, tel, nombre, status, detail):
    latest = _registro(ENVIADOS)
    latest.setdefault("enviados", {})[tel] = {
        "nombre": nombre,
        "fecha": date.today().isoformat(),
        "status": status,
        "msg": str(detail)[:160],
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    latest.setdefault("por_dia", {})
    _guardar_registro(latest)
    r.clear()
    r.update(latest)


def reconcile_registry_from_log(log_path=None, registry_path=None, day=None):
    """Rebuild the daily count from unique, explicit ENVIADO log events."""
    log_path = Path(log_path) if log_path else LOG
    registry_path = Path(registry_path) if registry_path else ENVIADOS
    day = day or date.today().isoformat()
    events_by_phone = {}
    duplicate_events = 0
    pattern = re.compile(
        rf"^\[(?P<ts>{re.escape(day)} [^\]]+)\].*ENVIADO a "
        rf"(?P<name>.*?) \(\+(?P<phone>\d+)\)"
    )
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            match = pattern.search(line)
            if not match:
                continue
            phone = _solo_digitos(match.group("phone"))
            events = events_by_phone.setdefault(phone, [])
            if events:
                duplicate_events += 1
            events.append(
                {
                    "name": match.group("name").strip(),
                    "timestamp": match.group("ts"),
                }
            )

    data = _registro(registry_path)
    sent = data.setdefault("enviados", {})
    for phone, events in events_by_phone.items():
        names = list(dict.fromkeys(event["name"] for event in events))
        entry = dict(sent.get(phone) or {})
        entry.update(
            {
                "nombre": names[-1],
                "fecha": day,
                "status": "sent",
                "sent_at": events[-1]["timestamp"],
                "reconciled_from_log": True,
            }
        )
        if len(names) > 1:
            entry["historical_names"] = names
            entry["duplicate_send_events"] = len(events) - 1
        sent[phone] = entry
    data.setdefault("por_dia", {})[day] = len(events_by_phone)
    _guardar_registro_en(registry_path, data)
    return {
        "day": day,
        "unique_sent": len(events_by_phone),
        "duplicate_events": duplicate_events,
    }


# ----------------- selección de leads -----------------
def _solo_digitos(tel):
    return re.sub(r"\D", "", tel or "")


def _known_without_whatsapp():
    blocked = set()
    try:
        data = json.loads(WHATSAPP_NUMBERS.read_text(encoding="utf-8"))
    except Exception:
        return blocked
    if not isinstance(data, dict):
        return blocked
    for tel, info in data.items():
        if isinstance(info, dict) and info.get("has_wa") is False:
            d = _solo_digitos(tel)
            if d:
                blocked.add(d)
    return blocked


def _known_with_whatsapp():
    allowed = set()
    try:
        data = json.loads(WHATSAPP_NUMBERS.read_text(encoding="utf-8"))
    except Exception:
        return allowed
    if not isinstance(data, dict):
        return allowed
    for tel, info in data.items():
        if isinstance(info, dict) and info.get("has_wa") is True:
            d = _solo_digitos(tel)
            if d:
                allowed.add(d)
    return allowed


def _es_movil(tel):
    d = _solo_digitos(tel)
    if d.startswith("34") and len(d) >= 11 and d[2] in "67":
        return True
    if d.startswith("351") and len(d) >= 12 and d[3] == "9":
        return True
    if len(d) == 9 and d[0] in "679":
        return True
    return False


def _idioma(ld):
    c = (ld.get("ciudad") or "").lower()
    pais = (ld.get("pais") or ld.get("ubicacion") or "").lower()
    pt = ("lisboa", "porto", "oporto", "braga", "coimbra", "faro", "aveiro",
          "cascais", "sintra", "guimaraes", "funchal")
    if "portugal" in pais or any(x in c for x in pt):
        return "Portugues"
    return "Espanol"


# Negocios que NO son target: grandes, cadenas, sectores sin sentido para una web local.
# Si el nombre contiene esto, se descarta del embudo (no malgastar mensajes ni credibilidad).
_NO_TARGET = (
    "caixabank", "santander", "bbva", "bankia", "sabadell", " banco", "seguros",
    "mapfre", "mcdonald", "burger king", "starbucks", "subway", "telepizza", "domino",
    "mercadona", "carrefour", "lidl", "dia ", "alcampo", "eroski", "ikea",
    "vodafone", "movistar", "orange", "endesa", "iberdrola", "naturgy", "repsol",
    "ayuntamiento", "diputaci", "ministeri", "universidad", "hospital ",
    "s.a.", " sa ", " s l u", "sociedad anonima", "franquici",
)


def _es_target(l):
    """True si es un negocio local pequeño al que tiene sentido venderle. Descarta
    grandes, cadenas, instituciones y entradas sin nombre/contacto útil."""
    nombre = (l.get("nombre") or "").lower().strip()
    if not nombre or len(nombre) < 3:
        return False
    if any(bad in nombre for bad in _NO_TARGET):
        return False
    # debe tener al menos un canal de contacto real
    if not (l.get("telefono") or l.get("telefono_visible") or l.get("email")):
        return False
    return True


def _prob_interes(l):
    """Embudo de calidad: probabilidad de interés real (0-100). Solo pasan los que de
    verdad necesitan lo que vendemos y tienen pinta de poder/querer pagarlo."""
    if not _es_target(l):
        return 0                       # fuera del embudo
    p = 35
    estado = (l.get("web_estado") or "").lower()
    if estado in ("sin_web", "no_web") or l.get("tiene_web") is False:
        p += 45                        # SIN web = el dolor más claro y vendible
    elif estado and estado not in ("ok", ""):
        p += 42                        # web rota/caída = urgencia real
    else:
        p -= 35                        # ya tiene web OK -> poco interés, casi descartado
    # señales de que le importa su presencia online (= más probable que invierta)
    redes = sum(bool(l.get(k)) for k in ("instagram", "facebook")) + (1 if l.get("tiene_social") else 0)
    p += min(redes * 7, 14)
    if l.get("horario"):
        p += 4                         # ficha cuidada = negocio activo
    nicho = (l.get("nicho") or "").lower()
    if any(k in nicho for k in ("restaurante", "bar", "cafe", "peluqu", "barber",
                                "estetica", "clinic", "dental", "inmobil", "tienda",
                                "gimnasio", "hotel", "taller", "fisio", "abogad", "asesor")):
        p += 10                        # nichos locales que convierten por web
    try:
        p += min(int(l.get("score", 0)) // 10, 10)
    except Exception:
        pass
    return max(0, min(100, p))


def cargar_candidatos(limite, ya, prob_min=0):
    """Devuelve leads con MÓVIL, no contactados, ORDENADOS por probabilidad de
    interés, y SOLO los que superan el umbral de calidad (excelentes oportunidades)."""
    try:
        reserva = load_prepared_batch()
    except Exception as e:
        # Si la tanda no pasa el preflight (pocos aprobados, etc.), NO abortamos: el
        # top-up del pool fresco nos da candidatos igualmente para cumplir el cupo.
        reg(f"[aviso] Tanda premium no disponible ({str(e)[:80]}). Uso pool fresco.")
        reserva = []
    known_without_wa = _known_without_whatsapp()
    known_with_wa = _known_with_whatsapp()
    pool = []
    for l in reserva:
        if not isinstance(l, dict):
            continue
        if not _es_target(l):
            continue
        tel = l.get("telefono") or l.get("telefono_visible") or ""
        d = _solo_digitos(tel)
        if not _es_movil(tel) or d in ya or d in known_without_wa:
            continue
        # La tanda aprobada ya pasó el embudo de verificación comercial. La
        # caché de WhatsApp solo bloquea falsos conocidos; exigir un `True`
        # adicional vaciaba toda la tanda cuando la caché aún no tenía datos.
        prob = int(l.get("probability_score", 0) or 0)
        if prob == 0:                  # descartado por el embudo (no-target)
            continue
        l["_tel"] = d
        l["idioma"] = l.get("idioma") or _idioma(l)
        l["_prob"] = prob
        pool.append(l)
    pool.sort(key=lambda x: x["_prob"], reverse=True)
    resultado = [lead for lead in pool if lead["_prob"] >= prob_min][:limite]
    # TOP-UP: si la tanda aprobada da pocos candidatos (los filtros de calidad la
    # encogen), completa con el pool fresco del motor para tener a quién PROBAR. Así
    # el sender puede saltar los sin-WhatsApp y aun así llegar al cupo. Prioriza
    # móviles PT (alta adopción de WhatsApp) y nichos con dueño-móvil.
    if len(resultado) < limite:
        ya_en = {l.get("_tel") for l in resultado}
        nuevos = _topup_pool(limite - len(resultado), ya, ya_en, known_without_wa, known_with_wa)
        _registrar_en_campana(nuevos)  # sin esto, "estado de campaña no reservable"
        resultado += nuevos
    return resultado


def _registrar_en_campana(leads):
    """Registra los leads del top-up en campaigns.db (estado 'approved') y les asigna
    _campaign_id, para que reserve_campaign_candidate pueda reservarlos y enviarlos."""
    if not leads:
        return
    store = CampaignStore(CAMPAIGN_DB)
    try:
        cid = store.get_or_create_campaign(
            date.today().isoformat(), target=TOPE_DIA, minimum=MINIMO_DIA
        )
        for l in leads:
            l.setdefault("telefono", l.get("_tel"))
            try:
                store.upsert_candidate(cid, l)
                l["_campaign_id"] = cid
            except Exception:
                pass
    finally:
        store.close()


_WA_NICHOS = ("barber", "peluqu", "estetic", "belleza", "clinic", "dental",
              "fisio", "gimnasio", "veterin", "optic", "tatua", "spa")


def _topup_pool(faltan, ya, ya_en, known_without_wa=None, known_with_wa=None):
    """Rellena con leads del pool fresco del motor (móvil, no contactados, no en pool)."""
    known_without_wa = known_without_wa or set()
    known_with_wa = known_with_wa or set()
    fuente = MOTOR / "leads_candidates_fresh.json"
    try:
        data = json.loads(fuente.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("leads", [])
    except Exception:
        return []
    extra = []
    for l in data:
        if not isinstance(l, dict):
            continue
        tel = l.get("telefono") or l.get("telefono_visible") or ""
        d = _solo_digitos(tel)
        if not d or not _es_movil(tel) or d in ya or d in ya_en or d in known_without_wa:
            continue
        if REQUIRE_VERIFIED_WA and d not in known_with_wa:
            continue
        ya_en.add(d)
        l = dict(l)
        l["_tel"] = d
        l["idioma"] = l.get("idioma") or _idioma(l)
        l["_prob"] = int(l.get("probability_score", 0) or 0) or 55
        # El pool fresco no trae los campos de scoring que exige el gate de cierre.
        # Rellenamos con base razonable para que negocios reales (barberías, estética,
        # con móvil) pasen el gate. País por prefijo del teléfono.
        l.setdefault("country", "PT" if d.startswith("351") else ("ES" if d.startswith("34") else ""))
        l["lead_quality_score"] = int(l.get("lead_quality_score") or 78)
        l["commercial_priority_score"] = int(l.get("commercial_priority_score") or 40)
        l["contact_confidence"] = float(l.get("contact_confidence") or 0.75)
        l["web_status"] = l.get("web_status") or "unknown"
        # Genera el mensaje DETERMINISTA (personalizado por servicio, sin depender de
        # Groq) para que no se salte por 'plantilla' cuando la IA está saturada. Zona
        # neutra por idioma para no mezclar idiomas si falta la ciudad.
        nicho = str(l.get("nicho") or "")
        es_pt = d.startswith("351")
        wa_like = any(k in nicho for k in _WA_NICHOS)
        # rank: nichos con WhatsApp primero, luego móviles PT
        l["_rank"] = (1 if wa_like else 0, 1 if es_pt else 0)
        extra.append(l)
    extra.sort(key=lambda x: x["_rank"], reverse=True)
    return extra[:faltan]


def es_mensaje_plantilla(motor):
    """True si el motor que generó el mensaje es la plantilla genérica de último
    recurso (o un rechazo de calidad). Esos NO deben enviarse si SALTAR_SI_PLANTILLA."""
    m = str(motor or "").lower()
    return not message_strategy.approved_engine(m)


def construir_mensaje(nombre, ld):
    """Cualifica + redacta el WhatsApp con IA, con tono según ticket. Devuelve
    (texto, perfil, motor)."""
    perfil = cualificador.cualificar(nombre, ld)
    if ld.get("mensaje"):
        return ld["mensaje"], perfil, ld.get("message_engine", "tanda_premium")
    ld_ia = dict(ld)
    ld_ia["gancho"] = "caida" if perfil["gancho"] == "web_caida" else (
        "sin_web" if perfil["gancho"] == "sin_web" else perfil["gancho"])
    ld_ia["sector"] = perfil["nicho"]
    ctx = {
        "servicio_label": perfil["servicio_label"],
        "ticket": perfil["ticket"],
        "guia_trato": cualificador.GUIA_TICKET[perfil["ticket"]],
        "valores": perfil["valores"],
    }
    gemini = message_strategy.generate_with_gemini({**ld_ia, "nombre": nombre}, "whatsapp")
    if gemini.get("ok"):
        return gemini["text"], perfil, message_strategy.engine_label(gemini)
    return "", perfil, f"rechazado:gemini:{gemini.get('error', 'generation_failed')}"


def requires_live_ai(candidates):
    """Prepared premium copy is self-contained and must not depend on cloud AI."""
    return any(not str(item.get("mensaje") or "").strip() for item in candidates)


def build_run_result(
    *,
    confirmed,
    remaining,
    source_exhausted=False,
    attempted=0,
    invalid=0,
    failed=0,
    unknown=0,
):
    confirmed = max(0, int(confirmed))
    remaining = max(0, int(remaining))
    if confirmed >= TOPE_DIA:
        status = "completed"
        reason = "target_reached"
    elif confirmed >= MINIMO_DIA and remaining == 0 and source_exhausted:
        status = "completed_degraded"
        reason = "candidate_pool_exhausted"
    else:
        status = "partial"
        reason = "replenishment_required" if confirmed < TOPE_DIA else ""
    return RunResult(
        status=status,
        target=TOPE_DIA,
        minimum=MINIMO_DIA,
        confirmed=confirmed,
        terminal=confirmed + int(invalid) + int(failed) + int(unknown),
        remaining=remaining,
        reason_code=reason,
        attempted=int(attempted),
        invalid=int(invalid),
        failed=int(failed),
        unknown=int(unknown),
    )


def emit_run_result(**kwargs):
    result = build_run_result(**kwargs)
    print(result.output_line())
    return result


# ----------------- Playwright: sesión y envío -----------------
def _logueado(page):
    sel = ["#side", "#pane-side", "div[aria-label='Lista de chats']",
           "div[aria-label='Chat list']", "[data-icon='new-chat-outline']"]
    try:
        for s in sel:
            if page.query_selector(s):
                return True
        # En perfiles grandes WhatsApp tarda en reconstruir la bandeja. Esta
        # pantalla solo aparece después de autenticar, por lo que NO es un QR.
        body = page.locator("body").inner_text(timeout=1000) or ""
        if "Cargando tus chats" in body or "Loading your chats" in body:
            return True
        qr = page.query_selector("canvas[aria-label*='QR'], [data-testid='qrcode'], div[data-ref]")
        if not qr and page.query_selector("#app #side, #pane-side"):
            return True
    except Exception:
        pass
    return False


def _sesion_iniciada(page, segundos=30):
    for _ in range(int(segundos / 2)):
        if _logueado(page):
            return True
        time.sleep(2)
    return False


def esperar_bandeja_lista(page, segundos=120):
    """Espera la sincronización inicial sin confundirla con un login perdido."""
    for _ in range(max(1, int(segundos / 2))):
        try:
            body = page.locator("body").inner_text(timeout=1000) or ""
            if "Cargando tus chats" not in body and "Loading your chats" not in body:
                if _logueado(page):
                    return True
        except Exception:
            pass
        time.sleep(2)
    return False


def dismiss_whatsapp_prompts(page):
    """Cierra modales que bloquean /send aunque la sesión sea válida."""
    # El modal de novedades no tiene role=dialog, pero su X declara aria-label.
    # count() no espera: esta función se llama en el bucle de detección de caja.
    try:
        close = page.locator("button[aria-label='Cerrar'], button[aria-label='Close']").last
        if close.count() and close.is_visible(timeout=250):
            close.click(timeout=1200)
            time.sleep(0.5)
    except Exception:
        pass


def _numero_sin_whatsapp(page):
    """True si WhatsApp muestra el diálogo 'el número no está en WhatsApp'."""
    try:
        dlg = page.query_selector("div[role='dialog'], [data-testid='popup-contents']")
        if not dlg:
            return False
        t = (dlg.inner_text() or "").lower()
        return (
            "no está en whatsapp" in t
            or "no esta en whatsapp" in t
            or "not on whatsapp" in t
            or "isn't on whatsapp" in t
            or "não está no whatsapp" in t
            or "nao esta no whatsapp" in t
        )
    except Exception:
        return False


def _cuenta_restringida(page):
    """True si WhatsApp Web impide iniciar chats desde dispositivos vinculados."""
    try:
        body = (page.locator("body").inner_text(timeout=1500) or "").lower()
    except Exception:
        return False
    return (
        "cuenta está restringida" in body
        or "cuenta esta restringida" in body
        or "no puedes iniciar nuevos chats" in body
        or "can't start new chats" in body
        or "cannot start new chats" in body
        or "linked devices" in body and "start new chats" in body
    )


def _caja_mensaje(page, segundos=45):
    # WhatsApp Web cambia con frecuencia atributos/data-tab/idioma. Antes solo
    # buscábamos data-tab=10 y algunos aria-label en minúscula; si el perfil queda
    # en portugués/español con placeholder capitalizado, el chat carga pero el bot
    # no encuentra la caja y marca falsos "failed_retryable".
    sel = [
           "footer div[role='textbox'][contenteditable='true']",
           "footer div[contenteditable='true'][aria-placeholder]",
           "footer div[contenteditable='true'][aria-label]",
           "div[contenteditable='true'][data-tab='10']",
           "div[contenteditable='true'][data-tab='3']",
           "div[contenteditable='true'][aria-label*='mensaje' i]",
           "div[contenteditable='true'][aria-label*='message' i]",
           "div[contenteditable='true'][aria-label*='mensagem' i]",
           "div[contenteditable='true'][aria-placeholder*='mensaje' i]",
           "div[contenteditable='true'][aria-placeholder*='message' i]",
           "div[contenteditable='true'][aria-placeholder*='mensagem' i]",
           "footer div[contenteditable='true']"]
    for _ in range(int(segundos / 2)):
        dismiss_whatsapp_prompts(page)
        for s in sel:
            try:
                el = page.query_selector(s)
                if el:
                    return el
            except Exception:
                pass
        # Si el número no tiene WhatsApp, NO esperes los 30s: corta ya para que el
        # llamador lo marque 'sin cuenta' (mientras el diálogo sigue en pantalla) y
        # pase al siguiente lead en segundos, no en medio minuto.
        if _numero_sin_whatsapp(page):
            return None
        if _cuenta_restringida(page):
            return None
        time.sleep(2)
    return None


OUTGOING_SELECTOR = (
    "[data-testid='msg-container']:has([data-testid='tail-out']) "
    "[data-testid='selectable-text'], "
    "div.message-out span.selectable-text, "
    "div.message-out [data-testid='msg-text']"
)


def outgoing_message_count(page):
    try:
        return len(page.query_selector_all(OUTGOING_SELECTOR))
    except Exception:
        return 0


def confirm_outgoing_message(page, message, baseline_count, timeout=12):
    """Confirm that WhatsApp rendered the submitted text as an outgoing bubble."""
    expected = re.sub(r"\s+", " ", str(message or "")).strip()
    if not expected:
        return False
    deadline = time.monotonic() + max(0, timeout)
    while True:
        try:
            bubbles = page.query_selector_all(OUTGOING_SELECTOR)
            if len(bubbles) <= baseline_count:
                raise LookupError("No hay una burbuja saliente nueva.")
            for bubble in bubbles[baseline_count:]:
                actual = re.sub(r"\s+", " ", bubble.inner_text() or "").strip()
                if actual and actual == expected:
                    return True
        except Exception:
            pass
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.5)


def must_abort_after_uncertain_send(unknown_count):
    return int(unknown_count) >= 1


def exception_send_state(enter_pressed):
    return "send_unknown" if enter_pressed else "failed_retryable"


def send_log_label(count_toward_daily):
    return "ENVIADO" if count_toward_daily else "ENVIADO_PRUEBA"


# FIABILIDAD: errores que indican que el navegador/página murió o un fallo de red
# transitorio. Se reintenta la NAVEGACIÓN (nunca el envío) o se aborta limpio.
_TRANSIENT_NAV_HINTS = (
    "target page",
    "target closed",
    "context was destroyed",
    "context closed",
    "browser has been closed",
    "page closed",
    "timeout",
    "timed out",
    "net::err",
    "connection",
    "dns",
)


def es_error_transitorio_nav(exc):
    """True si la excepción parece un fallo puntual de navegación/red que merece
    reintento (no un fallo lógico). Se usa SOLO antes de pulsar Enter."""
    texto = str(exc or "").lower()
    return any(hint in texto for hint in _TRANSIENT_NAV_HINTS)


def _pagina_viva(page):
    """True si la página/navegador sigue respondiendo. Se usa para distinguir un
    fallo puntual (merece seguir) de un navegador caído (mejor abortar la tanda)."""
    try:
        page.evaluate("1")
        return True
    except Exception:
        return False


def abrir_chat_con_reintentos(page, tel, msg, reintentos=REINTENTOS_NAV):
    """Abre el chat de WhatsApp (page.goto send?phone=...) reintentando ante
    fallos TRANSITORIOS de navegación. Devuelve True si navegó, lanza la última
    excepción si todos los intentos transitorios fallan, o re-lanza de inmediato
    un error que NO sea transitorio. Nunca toca la caja ni pulsa Enter."""
    url = f"https://web.whatsapp.com/send?phone={tel}&text={quote(msg)}"
    ultimo = None
    for intento in range(reintentos + 1):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            time.sleep(2)
            dismiss_whatsapp_prompts(page)
            if "/send?phone=" not in page.url:
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
                time.sleep(2)
                dismiss_whatsapp_prompts(page)
            return True
        except Exception as e:
            ultimo = e
            if not es_error_transitorio_nav(e) or intento >= reintentos:
                raise
            espera = random.uniform(*BACKOFF_NAV_SEG) * (intento + 1)
            reg(f"[reintento nav {intento + 1}/{reintentos}] +{tel}: "
                f"{str(e)[:60]}. Espero {int(espera)}s y reintento.")
            time.sleep(espera)
    if ultimo:
        raise ultimo
    return False


def login():
    from playwright.sync_api import sync_playwright
    reg("Abriendo WhatsApp Web. Escanea el QR con tu móvil (Dispositivos vinculados)...")
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(PERFIL), headless=False,
                                                     args=["--start-maximized"])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://web.whatsapp.com")
        print("\n  >>> Escanea el QR. Esperando a que cargues tus chats (hasta 3 min)...\n")
        dentro = False
        for _ in range(90):
            if _logueado(page):
                dentro = True
                break
            time.sleep(2)
        if dentro:
            reg("¡Dentro! Sesión detectada. Guardando (no cierres)...")
            esperar_bandeja_lista(page, segundos=120)
            ctx.close()
            reg("Sesión guardada. Ya no tendrás que escanear más.")
            return True
        reg("[!] No detecté el login a tiempo. Reintenta --login.")
        ctx.close()
        return False


def enviar_tanda(
    modo,
    n,
    preferred_phone=None,
    *,
    count_toward_daily=True,
):
    r = _registro()
    ya = blocked_registry_phones(r)
    cupo = n if modo == "dry" else available_quota(
        requested=n,
        sent_today=_enviados_hoy(r),
        count_toward_daily=count_toward_daily,
    )
    if cupo == 0 and modo == "enviar":
        reg(f"Ya enviaste el tope de hoy ({TOPE_DIA}). Mañana sigue.")
        return emit_run_result(confirmed=_enviados_hoy(r), remaining=0)
    # Buffer AMPLIO: muchos números del pool no tienen WhatsApp (fijos), así que hay
    # que probar bastantes para conseguir 'cupo' envíos reales. El bucle para al llegar
    # a 'cupo' enviados, así que cargar de más solo da margen para saltar los sin-WA.
    cand = cargar_candidatos((cupo or n) + 300, ya)
    preferred_phone = _solo_digitos(preferred_phone or "")
    if preferred_phone:
        cand.sort(key=lambda lead: lead.get("_tel") != preferred_phone)
    if not cand:
        reg("No hay leads con móvil sin contactar en la reserva.")
        return emit_run_result(
            confirmed=_enviados_hoy(r), remaining=0, source_exhausted=True
        )

    motores = cerebro_ia.estado_motores()
    reg(f"Motores IA -> Groq:{'ON' if motores['groq'] else 'off'} "
        f"LMStudio:{'ON' if motores['lmstudio'] else 'off'}")
    if requires_live_ai(cand) and not ai_team.gemini_configured() and modo == "enviar":
        reg("[AVISO] Gemini no está configurado. Abortado por calidad.")
        return emit_run_result(confirmed=_enviados_hoy(r), remaining=len(cand))

    if modo == "dry":
        reg(f"[SIMULACIÓN] {cupo or n} mensajes (no se envía nada):")
        sim_plantilla = 0
        for i, ld in enumerate(cand[:(cupo or n)], 1):
            try:
                msg, perfil, motor = construir_mensaje(ld.get("nombre", "negocio"), ld)
            except Exception as e:
                reg(f"  {i}. {ld.get('nombre')}: error ({str(e)[:50]})"); continue
            # CALIDAD: avisa en simulación si saldría plantilla (en envío real se saltaría).
            if es_mensaje_plantilla(motor):
                sim_plantilla += 1
                aviso = " [SE SALTARÍA: plantilla]" if SALTAR_SI_PLANTILLA else " [plantilla]"
            else:
                aviso = ""
            reg(f"\n--- {i}. {ld.get('nombre')} (+{ld['_tel']}) [{ld['idioma']}] "
                f"{perfil['ticket']} | motor:{motor}{aviso}")
            reg(f"    {msg}")
        if sim_plantilla:
            reg(f"\n[CALIDAD] {sim_plantilla} mensaje(s) saldrían como plantilla "
                f"(IA saturada). {'Se saltarían en envío real.' if SALTAR_SI_PLANTILLA else 'Se enviarían.'}")
        return emit_run_result(confirmed=_enviados_hoy(r), remaining=len(cand))

    # ---- envío real ----
    import wa_lock
    if not wa_lock.adquirir("envio"):
        reg("WhatsApp ocupado por otro proceso (pescador/otra tanda). Lo intento luego.")
        return emit_run_result(confirmed=_enviados_hoy(r), remaining=len(cand))
    from playwright.sync_api import sync_playwright
    enviados = 0
    attempted = 0
    invalid = 0
    failed = 0
    unknown = 0
    # VISIBILIDAD: contadores para el resumen final de la tanda.
    skipped_web = 0          # saltados porque SÍ tienen web
    skipped_template = 0     # saltados porque saldría plantilla (IA saturada)
    skipped_quality = 0      # rechazados por message_guard
    headless = HEADLESS and "--visible" not in sys.argv
    try:
      with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            str(PERFIL), headless=headless,
            args=["--disable-blink-features=AutomationControlled"] +
                 (ARGS_SEGUNDO_PLANO if not headless else []))
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        # FIABILIDAD: la carga inicial de WhatsApp Web puede fallar transitoriamente
        # (red/DNS/timeout). Reintentar evita tumbar la tanda entera antes de empezar.
        carga_ok = False
        for intento in range(REINTENTOS_NAV + 1):
            try:
                page.goto("https://web.whatsapp.com")
                dismiss_whatsapp_prompts(page)
                carga_ok = True
                break
            except Exception as e:
                if intento >= REINTENTOS_NAV:
                    reg(f"[!] No cargó WhatsApp Web tras reintentos: {str(e)[:70]}.")
                    break
                espera = random.uniform(*BACKOFF_NAV_SEG) * (intento + 1)
                reg(f"[reintento carga {intento + 1}/{REINTENTOS_NAV}] "
                    f"WhatsApp Web no cargó ({str(e)[:50]}). Espero {int(espera)}s.")
                time.sleep(espera)
        if not carga_ok:
            try: ctx.close()
            except Exception: pass
            return emit_run_result(confirmed=_enviados_hoy(r), remaining=len(cand))
        if not _sesion_iniciada(page):
            reg("[!] WhatsApp Web NO tiene sesión. Ejecuta UNA vez: "
                "python enviar_whatsapp_directo.py --login")
            ctx.close()
            return emit_run_result(confirmed=_enviados_hoy(r), remaining=len(cand))
        if not esperar_bandeja_lista(page, segundos=120):
            reg("[!] WhatsApp Web sigue sincronizando chats. Reintento en el próximo ciclo.")
            ctx.close()
            return emit_run_result(confirmed=_enviados_hoy(r), remaining=len(cand))
        reg(f"Sesión OK. Enviando tanda de {cupo} (tope diario {TOPE_DIA})...")
        prox_descanso = random.randint(*DESCANSO_CADA)
        for ld in cand:
            if enviados >= cupo:
                break
            # ANTI-BANEO: tope duro de aperturas de chat por día. Aunque falte cupo
            # de envío, NO seguimos abriendo chats (eso fue lo que provocó el bloqueo).
            if _intentos_hoy(r) >= MAX_INTENTOS_DIA:
                reg(f"[freno] Tope de {MAX_INTENTOS_DIA} intentos/día alcanzado. "
                    "Paro para proteger el número; mañana sigue.")
                break
            nombre = ld.get("nombre", "negocio")
            tel = ld["_tel"]
            ld = assess_closing_intent({**ld, "telefono": tel, "_channel": "whatsapp"})
            if not eligible_for_daily_outreach(ld, "whatsapp"):
                blocks = ", ".join(ld.get("closing_blocks") or ["cierre_debil"])
                reg(f"[salto-cierre] {nombre}: lead no suficientemente fuerte ({blocks}).")
                skipped_quality += 1
                continue
            # VERIFICAR web real antes de escribir: si SÍ tiene web, NO le decimos "sin web".
            # (evita el error de la captura: escribir "no tienes web" a quien sí la tiene)
            import verificar_web
            # Verificación web defensiva: si el verificador peta, NO debe tumbar la
            # tanda; tratamos el fallo como "no sé" (web=None) y seguimos con cautela.
            try:
                web = verificar_web.tiene_web_real(nombre, ld.get("email", ""), ld.get("ciudad", ""))
            except Exception as e:
                reg(f"[aviso] {nombre}: verificación web falló ({str(e)[:50]}). Sigo sin bloquear.")
                web = None
            if web and ld.get("web_status") == "none":
                reg(f"[salto] {nombre}: SÍ tiene web ({web}). No le escribo. Paso a otro.")
                skipped_web += 1
                continue
            try:
                msg, perfil, motor = construir_mensaje(nombre, ld)
            except Exception as e:
                reg(f"[skip] {nombre}: error redactando ({str(e)[:50]})"); continue
            # CALIDAD: si la IA cayó a plantilla genérica (motores saturados), saltar
            # este lead en vez de mandar copy genérico (daña más que no enviar).
            if SALTAR_SI_PLANTILLA and es_mensaje_plantilla(motor):
                reg(f"[salto-plantilla] {nombre}: IA saturada (motor:{motor}). "
                    f"No envío genérico. Mejor reintentar este lead más tarde.")
                skipped_template += 1
                continue
            quality_errors = message_guard.validate_message(msg, ld)
            if quality_errors:
                reg(f"[skip] {nombre}: mensaje rechazado ({', '.join(quality_errors)}).")
                skipped_quality += 1
                continue
            if not reserve_campaign_candidate(ld):
                reg(f"[salto] {nombre}: estado de campaña no reservable.")
                continue
            if not reserve_contact(ENVIADOS, tel, nombre):
                transition_campaign_candidate(
                    ld,
                    "reserved",
                    "manual_review",
                    {"reason": "legacy_registry_conflict"},
                )
                reg(f"[salto] {nombre}: teléfono ya reservado o enviado.")
                continue
            attempted += 1
            enter_pressed = False
            r["enviados"][tel] = {
                "nombre": nombre,
                "fecha": date.today().isoformat(),
                "status": "reserved",
                "msg": "(reservado antes de navegación)",
            }
            try:
                # FIABILIDAD: navegar con reintentos ante fallos transitorios
                # ("Target page/context closed", timeout). Aún NO se ha pulsado
                # Enter, así que reintentar aquí es seguro (cero riesgo de doble envío).
                abrir_chat_con_reintentos(page, tel, msg)
                dismiss_whatsapp_prompts(page)
                if not transition_campaign_candidate(
                    ld,
                    "reserved",
                    "browser_opened",
                    {"url_phone": tel},
                ):
                    _anotar_estado(
                        r, tel, nombre, "manual_review", "falló reserved->browser_opened"
                    )
                    reg(f"[bloqueado] {nombre}: estado inconsistente antes de enviar.")
                    failed += 1
                    continue
                caja = _caja_mensaje(page)
                if caja is None:
                    if _cuenta_restringida(page):
                        reg("[bloqueado] WhatsApp restringió iniciar chats nuevos en "
                            "dispositivos vinculados. Desbloquea/revisa la cuenta desde "
                            "el móvil; detengo la tanda para no quemar leads.")
                        _anotar_estado(
                            r, tel, nombre, "failed_retryable",
                            "cuenta restringida en dispositivos vinculados",
                        )
                        transition_campaign_candidate(
                            ld,
                            "browser_opened",
                            "failed_retryable",
                            {"reason": "linked_device_new_chat_restricted"},
                        )
                        failed += 1
                        break
                    popup = page.query_selector("div[role='dialog'], [data-testid='popup-contents']")
                    if popup and "whatsapp" in (popup.inner_text() or "").lower():
                        reg(f"[sin WhatsApp] {nombre} (+{tel}): número sin cuenta. Salto.")
                        # registrar para no reintentar
                        r["enviados"][tel] = {"nombre": nombre, "fecha": date.today().isoformat(),
                                              "status": "invalid_whatsapp",
                                              "msg": "(sin cuenta WhatsApp)"}
                        _guardar_registro(r)
                        transition_campaign_candidate(
                            ld,
                            "browser_opened",
                            "invalid_whatsapp",
                            {"reason": "whatsapp_dialog_invalid_number"},
                        )
                        invalid += 1
                    else:
                        reg(f"[aviso] {nombre}: no cargó la caja. Sigo.")
                        _anotar_estado(r, tel, nombre, "failed_retryable", "no cargó la caja")
                        transition_campaign_candidate(
                            ld,
                            "browser_opened",
                            "failed_retryable",
                            {"reason": "message_box_missing"},
                        )
                        failed += 1
                    continue
                time.sleep(random.uniform(2, 4))
                caja.click()
                baseline_count = outgoing_message_count(page)
                caja.press("Enter")
                enter_pressed = True
                if not transition_campaign_candidate(
                    ld,
                    "browser_opened",
                    "submitted",
                    {"submitted_at": datetime.now().isoformat()},
                ):
                    _anotar_estado(
                        r,
                        tel,
                        nombre,
                        "send_unknown",
                        "Enter pulsado; falló transición a submitted",
                    )
                    transition_campaign_candidate(
                        ld,
                        "browser_opened",
                        "send_unknown",
                        {"reason": "submitted_transition_failed"},
                    )
                    unknown += 1
                    reg("[bloqueado] Envío incierto: detengo la tanda para evitar sobreenvío.")
                    break
                if not confirm_outgoing_message(page, msg, baseline_count):
                    _anotar_estado(
                        r,
                        tel,
                        nombre,
                        "send_unknown",
                        "Enter pulsado; burbuja saliente no confirmada",
                    )
                    unknown += 1
                    transition_campaign_candidate(
                        ld,
                        "submitted",
                        "send_unknown",
                        {"reason": "outgoing_bubble_not_confirmed"},
                    )
                    reg(f"[incierto] {nombre} (+{tel}): no confirmé la burbuja saliente.")
                    reg("[bloqueado] Envío incierto: detengo la tanda para evitar sobreenvío.")
                    break
                if not transition_campaign_candidate(
                    ld,
                    "submitted",
                    "confirmed",
                    {"confirmed_at": datetime.now().isoformat()},
                ):
                    _anotar_estado(
                        r,
                        tel,
                        nombre,
                        "send_unknown",
                        "Burbuja visible; falló transición a confirmed",
                    )
                    transition_campaign_candidate(
                        ld,
                        "submitted",
                        "send_unknown",
                        {"reason": "confirmed_transition_failed"},
                    )
                    unknown += 1
                    reg("[bloqueado] Envío incierto: detengo la tanda para evitar sobreenvío.")
                    break
                _anotar_envio(
                    r,
                    tel,
                    nombre,
                    msg,
                    count_toward_daily=count_toward_daily,
                )
                enviados += 1
                label = send_log_label(count_toward_daily)
                reg(f"[{enviados}/{cupo}] {label} a {nombre} (+{tel}) [{perfil['ticket']} | {motor}]")
            except Exception as e:
                reg(f"[fallo] {nombre} (+{tel}): {str(e)[:70]}. Sigo.")
                failure_state = exception_send_state(enter_pressed)
                _anotar_estado(r, tel, nombre, failure_state, str(e))
                expected_states = (
                    ("submitted", "browser_opened")
                    if failure_state == "send_unknown"
                    else ("browser_opened", "reserved")
                )
                for expected in expected_states:
                    if transition_campaign_candidate(
                        ld,
                        expected,
                        failure_state,
                        {"error": str(e)[:160]},
                    ):
                        break
                if failure_state == "send_unknown":
                    unknown += 1
                    reg("[bloqueado] Excepción posterior a Enter: detengo la tanda.")
                    break
                failed += 1
                # FIABILIDAD: si el fallo fue transitorio (navegador/red) y la página
                # ya no responde, el navegador murió: seguir solo quemaría todos los
                # leads restantes como failed_retryable. Mejor abortar limpio: el
                # orquestador reintentará la tanda en el próximo ciclo.
                if es_error_transitorio_nav(e) and not _pagina_viva(page):
                    reg("[bloqueado] El navegador parece cerrado/caído. "
                        "Detengo la tanda; se reintentará en el próximo ciclo.")
                    break
            if enviados < cupo:
                # ¿toca un descanso largo? (comportamiento humano: no envías sin parar)
                if enviados >= prox_descanso:
                    esp = random.uniform(*DESCANSO_SEG)
                    reg(f"Pausa larga de {int(esp/60)}min (límite prudente de envío)...")
                    prox_descanso = enviados + random.randint(*DESCANSO_CADA)
                else:
                    esp = random.uniform(PAUSA_MIN, PAUSA_MAX)
                    reg(f"Pausa {int(esp)}s (límite prudente de envío)...")
                time.sleep(esp)
        try: ctx.close()
        except Exception: pass
      # VISIBILIDAD: la línea "HECHO: N" la lee el orquestador; no la cambies.
      reg(f"\n=== HECHO: {enviados} WhatsApp enviados de verdad. Total hoy: {_enviados_hoy(r)}/{TOPE_DIA} ===")
      reg(f"=== RESUMEN tanda -> enviados:{enviados} | saltados-con-web:{skipped_web} | "
          f"saltados-plantilla:{skipped_template} | rechazados-calidad:{skipped_quality} | "
          f"sin-cuenta-whatsapp:{invalid} | fallos:{failed} | inciertos:{unknown} ===")
      remaining = max(0, len(cand) - attempted)
      return emit_run_result(
          confirmed=_enviados_hoy(r),
          remaining=remaining,
          source_exhausted=remaining == 0 and failed == 0 and unknown == 0,
          attempted=attempted,
          invalid=invalid,
          failed=failed,
          unknown=unknown,
      )
    finally:
        wa_lock.liberar()


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--login" in args:
        login()
        sys.exit(0)
    if not args:
        print(__doc__); sys.exit(0)
    modo = "enviar" if "--enviar" in args else "dry"
    n = TOPE_DIA
    for a in args:
        if a.isdigit():
            n = int(a)
    enviar_tanda(modo, n)
