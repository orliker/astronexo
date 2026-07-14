# -*- coding: utf-8 -*-
"""
PASO 1 - BUSCADOR DE LEADS con EMBUDO DE CALIDAD (gratis, sin API key obligatoria).

Fuentes:
  - OpenStreetMap (Nominatim + Overpass): negocios locales reales por ciudad/nicho.
  - DuckDuckGo (opcional): correos expuestos de negocios en redes.
Verificacion de webs: Scrapling StealthyFetcher (indetectable) con fallback urllib.

EMBUDO de 3 etapas (lo importante de esta version):
  Etapa 1 - CRUDO:      todo lo que devuelven las fuentes para las ciudades de hoy.
  Etapa 2 - UTILES:     filtros duros (nombre + contactable + nicho + no repetido).
  Etapa 3 - EXCELENTES: scoring y se queda con el TOP-N de mayor probabilidad.

Mezcla de canal: ~70% email / ~30% WhatsApp, reservando WhatsApp a los de mas score.
Anti-agotamiento: cooldown por ciudad (no se re-rasca hasta pasados N dias).

Salida: leads_raw.json
Uso:    python 1_buscar_leads.py
"""
import re
import sys
import os
import datetime as _dt
import concurrent.futures
import re as _scope_re
from pathlib import Path

import config
import mensajes
import core_red
import core_scraper
import core_fuentes
import core_validacion
import core_registro
from core_validacion import email_formato_ok, EMAIL_EXTRACT_RE, EMAIL_BASURA
import core_throttle
from core_io import leer_json, escribir_json
from core_log import log
from core_throttle import pausa_humana

try:
    from duckduckgo_search import DDGS
    HAS_DDG = True
except ImportError:
    HAS_DDG = False

AQUI = Path(__file__).parent
_SCOPE = _scope_re.sub(r"[^a-z0-9_-]+", "", os.environ.get("ASTRONEXO_CAMPAIGN_SCOPE", "").lower())
_SUFFIX = f"_{_SCOPE}" if _SCOPE else ""
SALIDA = AQUI / f"leads_raw{_SUFFIX}.json"
FRESH_CANDIDATES = AQUI / f"leads_candidates_fresh{_SUFFIX}.json"
HISTORIAL = AQUI / f"historial_ids{_SUFFIX}.json"
COOLDOWN = AQUI / f"ciudades_cooldown{_SUFFIX}.json"


def _checked_now():
    return _dt.datetime.now(_dt.UTC).replace(tzinfo=None)



# ===========================================================================
# OSM: geocodificacion + consulta Overpass
# ===========================================================================
def geocodificar(ciudad):
    """Devuelve (south, west, north, east) de la ciudad via Nominatim."""
    log.info("-> Geocodificando: %s", ciudad)
    arr = core_red.get_json(config.NOMINATIM_URL,
                            {"q": ciudad, "format": "json", "limit": 1},
                            ua=config.USER_AGENT)
    pausa_humana(media=1.3, sigma=0.3, minimo=1.1)  # cortesia Nominatim (max 1/seg)
    if not arr:
        return None
    try:
        bb = arr[0]["boundingbox"]  # [south, north, west, east] (strings)
        south, north, west, east = float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3])
        return (south, west, north, east)
    except (KeyError, IndexError, ValueError) as e:
        log.warning("   ! No pude geocodificar %s: %s", ciudad, e)
        return None


def construir_query(bbox):
    s, w, n, e = bbox
    box = f"({s},{w},{n},{e})"
    lineas = []
    for datos in config.NICHOS.values():
        for spec in datos["osm"]:
            key, _, val = spec.partition("=")
            for tipo in ("node", "way"):
                lineas.append(f'  {tipo}["{key}"="{val}"]{box};')
    cuerpo = "\n".join(lineas)
    return f"[out:json][timeout:90];\n(\n{cuerpo}\n);\nout tags center;"


def detectar_nicho(tags):
    for nombre, datos in config.NICHOS.items():
        for spec in datos["osm"]:
            key, _, val = spec.partition("=")
            if tags.get(key) == val:
                return nombre
    return None


# Prefijo telefonico por pais, inferido de la ciudad/ubicacion del lead. Asi un
# numero local (sin codigo de pais) se internacionaliza correctamente segun donde
# este el negocio, en vez de asumir siempre Portugal.
_PREFIJO_POR_PAIS = [
    ("united states", "1"), ("usa", "1"), ("canada", "1"),
    ("portugal", "351"), ("espana", "34"), ("españa", "34"), ("spain", "34"),
    ("mexico", "52"), ("méxico", "52"),
    ("colombia", "57"), ("argentina", "54"), ("chile", "56"), ("peru", "51"),
    ("uruguay", "598"), ("costa rica", "506"), ("panama", "507"),
    ("italia", "39"), ("italy", "39"), ("france", "33"), ("francia", "33"),
    ("netherlands", "31"), ("holanda", "31"), ("germany", "49"), ("alemania", "49"),
    ("ireland", "353"), ("uk", "44"), ("united kingdom", "44"), ("england", "44"),
]

# Codigos de pais conocidos que YA pueden venir al inicio de un numero internacional.
_CODIGOS_CONOCIDOS = ("351", "34", "52", "57", "54", "56", "51", "598", "506",
                      "507", "39", "33", "31", "49", "353", "44", "55")


def _prefijo_de_ciudad(ciudad):
    c = (ciudad or "").lower()
    for clave, pref in _PREFIJO_POR_PAIS:
        if clave in c:
            return pref
    return "351"  # por defecto Portugal (mercado base)


def normalizar_tel(raw, ciudad=""):
    if not raw:
        return ""
    raw = raw.split(";")[0]
    digits = "".join(c for c in raw if c.isdigit())
    if not digits:
        return ""
    if str(raw).strip().startswith("+1") and len(digits) == 11:
        return digits
    # Si ya empieza por un codigo de pais conocido, se respeta tal cual.
    if any(digits.startswith(c) for c in _CODIGOS_CONOCIDOS):
        return digits
    # Numero local (sin codigo de pais): anteponemos el prefijo segun la ciudad.
    return _prefijo_de_ciudad(ciudad) + digits


def extraer(el, ciudad):
    tags = el.get("tags", {})
    if core_validacion.negocio_cerrado(tags):
        return None  # negocio cerrado/abandonado -> nunca lo contactamos
    nicho = detectar_nicho(tags)
    if not nicho:
        return None
    nombre = tags.get("name") or tags.get("brand")
    if not nombre:
        return None  # sin nombre no sirve para personalizar

    web = tags.get("website") or tags.get("contact:website") or tags.get("url") or ""
    tel = tags.get("phone") or tags.get("contact:phone") or tags.get("contact:mobile") or ""
    email = tags.get("email") or tags.get("contact:email") or ""
    insta = tags.get("contact:instagram") or ""
    face = tags.get("contact:facebook") or ""

    direccion = " ".join(filter(None, [
        tags.get("addr:street", ""), tags.get("addr:housenumber", ""),
        tags.get("addr:city", "") or tags.get("addr:town", ""),
    ])).strip()

    if "center" in el:
        lat, lon = el["center"].get("lat"), el["center"].get("lon")
    else:
        lat, lon = el.get("lat"), el.get("lon")

    tel_norm = normalizar_tel(tel, ciudad)
    hours_raw = tags.get("opening_hours", "")
    hours_meta = core_validacion.availability_metadata(
        hours_raw,
        checked_at=_checked_now(),
        source="osm_opening_hours",
    )
    return {
        "id": f'{el.get("type","?")}/{el.get("id","")}',
        "nombre": nombre.strip(),
        "nicho": nicho,
        "telefono": tel_norm,
        "telefono_visible": tel,
        "web": web.strip(),
        "email": email.strip(),
        "instagram": insta,
        "facebook": face,
        "brand": tags.get("brand", ""),
        "brand_wikidata": tags.get("brand:wikidata", ""),
        "is_chain": bool(tags.get("brand:wikidata")),
        "direccion": direccion,
        "lat": lat, "lon": lon,
        "tiene_web": bool(web),
        "tiene_tel": bool(tel_norm),
        "tiene_social": bool(insta or face),
        "horario": hours_meta["opening_hours_raw"],
        "opening_hours_raw": hours_meta["opening_hours_raw"],
        "hours_source": hours_meta["hours_source"],
        "hours_checked_at": hours_meta["hours_checked_at"],
        "opens_saturday": hours_meta["opens_saturday"],
        "opens_sunday": hours_meta["opens_sunday"],
        "ciudad": ciudad.split(",")[0],
        "ubicacion": ciudad,
    }


# ===========================================================================
# Verificacion de webs (en paralelo) usando core_scraper (Scrapling stealth)
# ===========================================================================
def enriquecer_webs(leads):
    # Verificar TODAS las webs (miles) es innecesario y lento. Priorizamos las de
    # mayor valor preliminar (nicho con mas peso) y limitamos a MAX_VERIFICAR_WEBS.
    con_web = [l for l in leads if l["tiene_web"]]
    con_web.sort(key=lambda l: -config.NICHOS.get(l.get("nicho", ""), {}).get("weight", 0))
    objetivo = con_web[:config.MAX_VERIFICAR_WEBS]
    if not objetivo:
        for l in leads:
            l["web_estado"] = "sin_web"
        return
    log.info("-> Verificando %d sitios web (rapido; urllib + rescate anti-bot)...", len(objetivo))
    # urllib es rapido, aguanta muchos hilos en paralelo.
    with concurrent.futures.ThreadPoolExecutor(max_workers=24) as ex:
        futs = {ex.submit(core_scraper.analizar_web, l["web"]): l for l in objetivo}
        for fut in concurrent.futures.as_completed(futs):
            l = futs[fut]
            try:
                r = fut.result()
            except Exception as e:
                log.debug("   ! verificacion fallo en %s: %s", l.get("nombre"), e)
                r = None
            if r:
                if r["email"] and not l.get("email"):
                    l["email"] = r["email"]
                l["web_estado"] = r["estado"]
                l["web_https"] = r["https"]
                l["web_mobile"] = r["mobile"]
                l["web_lento"] = r["lento"]
                l["web_titulo"] = r["titulo"]
    caidas = sum(1 for l in objetivo if l.get("web_estado") == "caida")
    mejorables = sum(1 for l in objetivo if l.get("web_estado") == "mejorable")
    log.info("   + verificadas. Caidas: %d, mejorables: %d", caidas, mejorables)
    for l in leads:
        if not l["tiene_web"]:
            l["web_estado"] = "sin_web"
        elif "web_estado" not in l:
            # Web no verificada (mas alla del tope): estado neutro, no la penalizamos.
            l["web_estado"] = "ok"


# ===========================================================================
# Historial (no repetir leads) + cooldown de ciudades (no re-rascar)
# ===========================================================================
def cargar_historial():
    return set(leer_json(HISTORIAL, []) or [])


def guardar_historial(ids):
    escribir_json(HISTORIAL, sorted(ids))


def ciudades_en_cooldown():
    """Devuelve set de ciudades rascadas hace < COOLDOWN_CIUDAD_DIAS dias."""
    data = leer_json(COOLDOWN, {}) or {}
    hoy = _dt.date.today()
    en_cd = set()
    for ciudad, fecha_str in data.items():
        try:
            f = _dt.date.fromisoformat(fecha_str)
            if (hoy - f).days < config.COOLDOWN_CIUDAD_DIAS:
                en_cd.add(ciudad)
        except (ValueError, TypeError):
            continue
    return en_cd


def marcar_ciudades_rascadas(ciudades):
    data = leer_json(COOLDOWN, {}) or {}
    hoy = _dt.date.today().isoformat()
    for c in ciudades:
        data[c] = hoy
    escribir_json(COOLDOWN, data)


# ===========================================================================
# DuckDuckGo (busqueda profunda opcional)
# ===========================================================================
def buscar_en_duckduckgo(ciudad):
    if not HAS_DDG:
        return []
    log.info("-> Escaneando redes (DDG) para %s...", ciudad)
    nuevos = []
    checked_at = _checked_now()
    dorks = [
        f'(site:instagram.com OR site:linkedin.com/company) "{ciudad}" '
        f'("restaurante" OR "clinica" OR "barberia" OR "agencia") "@gmail.com"',
    ]
    try:
        with DDGS() as ddgs:
            for q in dorks:
                pausa_humana(media=1.2, sigma=0.4, minimo=0.8)
                resultados = ddgs.text(q, max_results=10) or []
                for r in resultados:
                    texto = (r.get("body", "") or "") + " " + (r.get("title", "") or "")
                    m = EMAIL_EXTRACT_RE.search(texto)
                    if not m:
                        continue
                    email = m.group(0).lower()
                    if any(b in email for b in EMAIL_BASURA):
                        continue
                    titulo = (r.get("title", "") or "").split("-")[0].split("|")[0].strip() \
                        or email.split("@")[0]
                    t_low = texto.lower()
                    nicho = "negocio"
                    if "restaurante" in t_low or "food" in t_low:
                        nicho = "restaurante"
                    elif any(x in t_low for x in ("clinica", "dental", "medical")):
                        nicho = "clinica_medica"
                    elif "barber" in t_low or "salon" in t_low:
                        nicho = "barberia_peluqueria"
                    hours_meta = core_validacion.availability_metadata(
                        "",
                        checked_at=checked_at,
                        source="duckduckgo_search",
                    )
                    nuevos.append({
                        "id": "ddg/" + email, "nombre": titulo, "nicho": nicho,
                        "telefono": "", "telefono_visible": "", "web": r.get("href", ""),
                        "email": email,
                        "instagram": "instagram.com" in r.get("href", ""),
                        "facebook": "facebook.com" in r.get("href", ""),
                        "direccion": ciudad, "lat": 0, "lon": 0,
                        "tiene_web": True, "tiene_tel": False, "tiene_social": True,
                        "horario": hours_meta["opening_hours_raw"],
                        "opening_hours_raw": hours_meta["opening_hours_raw"],
                        "hours_source": hours_meta["hours_source"],
                        "hours_checked_at": hours_meta["hours_checked_at"],
                        "opens_saturday": hours_meta["opens_saturday"],
                        "opens_sunday": hours_meta["opens_sunday"],
                        "web_estado": "ok", "tiene_email": True,
                        "canal": "email", "ciudad": ciudad.split(",")[0], "ubicacion": ciudad,
                    })
    except Exception as e:
        log.warning("   ! Error en busqueda profunda DDG: %s", e)
    if nuevos:
        log.info("   + %d prospectos via DDG.", len(nuevos))
    return nuevos


# ===========================================================================
# EMBUDO: util -> excelente, con mezcla de canal 70/30
# ===========================================================================
def es_util(lead, historial, contactados=None):
    """Etapa 2: filtro duro. True si el lead merece pasar a scoring."""
    if lead["id"] in historial:
        return False
    if not lead.get("nombre"):
        return False
    # No re-contactar a quien ya esta en el registro de contactos.
    if contactados:
        clave = lead.get("email") or lead.get("telefono")
        if clave and clave in contactados:
            return False
    if lead["nicho"] not in config.NICHOS and not lead.get("email"):
        return False  # nicho desconocido y sin email -> descartar
    return bool(lead.get("email") or lead.get("tiene_tel"))


def asignar_canal_y_score(lead):
    """Calcula score/tier y asigna canal preferente (email si lo tiene)."""
    score, tier, motivos = mensajes.puntuar(lead)
    lead["score"], lead["tier"], lead["motivos"] = score, tier, motivos
    lead["tiene_email"] = bool(lead.get("email"))
    # Solo consideramos WhatsApp si el numero es de un pais donde WhatsApp se usa
    # (PT/ES/Latam/Europa). Un fijo de USA (+1) casi nunca tiene WhatsApp -> no
    # tiene sentido marcarlo para ese canal (daria "no_whatsapp" al enviar).
    wa_ok = core_validacion.tiene_whatsapp_probable(lead.get("telefono", ""))
    if lead["tiene_email"]:
        lead["canal_pref"] = "email"
    elif lead["tiene_tel"] and wa_ok:
        lead["canal_pref"] = "whatsapp"
    else:
        lead["canal_pref"] = "ninguno"
    return score


def _contactable_basico(l):
    """Filtro de basura rapido (sin red): formato de email/tel y no-cerrado.
    Limpia el email invalido y deja el lead solo si queda email O telefono validos."""
    em = (l.get("email") or "").strip()
    if em and not core_validacion.email_formato_ok(em):
        l["email"] = ""  # email basura -> lo borramos
        em = ""
    tel = l.get("telefono") or ""
    tel_ok = core_validacion.telefono_ok(tel)
    if not tel_ok:
        l["telefono"] = ""
        l["tiene_tel"] = False
    l["tiene_email"] = bool(em)
    # Web caida y sin ningun contacto valido = probablemente cerrado -> fuera.
    if l.get("web_estado") == "caida" and not em and not tel_ok:
        return False
    return bool(em or tel_ok)


def _verificar_buzones(excelentes):
    """Verifica via SMTP que el buzon existe (sin enviar) en los leads de email.
    Si el servidor RECHAZA el buzon, reasigna a WhatsApp (si tiene tel) o descarta.

    Se hace EN PARALELO porque cada verificacion puede tardar varios segundos
    (algunos servidores bloquean el chequeo). Secuencial serian minutos; en
    paralelo, segundos. Solo afecta a los finalistas de canal email."""
    email_finalistas = [l for l in excelentes if l.get("canal") == "email"]
    if not email_finalistas:
        return excelentes
    log.info("-> Verificando buzon real (SMTP, sin enviar, en paralelo) de %d emails...",
             len(email_finalistas))

    # email -> resultado (True/False/None). email_contactable devuelve True salvo
    # rechazo explicito del servidor (politica: ante duda, mantener).
    contactable = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
        futs = {ex.submit(core_validacion.email_contactable, l["email"]): l["email"]
                for l in email_finalistas}
        for fut in concurrent.futures.as_completed(futs):
            em = futs[fut]
            try:
                contactable[em] = fut.result()
            except Exception:
                contactable[em] = True  # ante error, no descartar

    descartados, reasignados = 0, 0
    salida = []
    for l in excelentes:
        if l.get("canal") != "email":
            salida.append(l)
            continue
        if contactable.get(l["email"], True):
            salida.append(l)  # buzon ok o duda -> se mantiene
        elif l.get("telefono") and core_validacion.telefono_ok(l["telefono"]):
            l["canal"] = "whatsapp"   # email muerto pero tiene tel -> WhatsApp
            reasignados += 1
            salida.append(l)
        else:
            descartados += 1  # email muerto y sin tel -> fuera
    log.info("   + buzones muertos: %d descartados, %d reasignados a WhatsApp.",
             descartados, reasignados)
    return salida


def seleccionar_excelentes(utiles):
    """Etapa 3: top-N por score con mezcla de canal 70/30 y WhatsApp garantizado.

    - WhatsApp se reserva a los de MAYOR score (convierte mas).
    - Email se prioriza en volumen (mas seguro/escalable).
    - Si falta de un canal, se rellena con el otro (no se descartan buenos leads).
    """
    for l in utiles:
        asignar_canal_y_score(l)

    # Solo nos quedamos con leads que superen el minimo de calidad.
    candidatos = [l for l in utiles if l["score"] >= config.SCORE_MINIMO_UTIL]
    candidatos.sort(key=lambda l: -l["score"])

    top_n = config.TOP_N_EXCELENTES
    cupo_wa = min(config.WHATSAPP_MAX_DIA, int(round(top_n * config.RATIO_WHATSAPP)))
    cupo_email = top_n - cupo_wa

    seleccion, usados = [], set()

    # 1) WhatsApp PRIMERO, a los de mayor score con WhatsApp probable (PT/ES/Latam,
    #    no fijos USA). canal_pref == "whatsapp" ya garantiza el prefijo correcto.
    wa_pool = [l for l in candidatos if l["canal_pref"] == "whatsapp"]
    for l in wa_pool:
        if len([x for x in seleccion if x["canal"] == "whatsapp"]) >= cupo_wa:
            break
        l["canal"] = "whatsapp"
        seleccion.append(l)
        usados.add(l["id"])

    # 2) Email para llenar el resto, por score.
    email_pool = [l for l in candidatos if l["id"] not in usados and l.get("tiene_email")]
    for l in email_pool:
        if len([x for x in seleccion if x["canal"] == "email"]) >= cupo_email:
            break
        l["canal"] = "email"
        seleccion.append(l)
        usados.add(l["id"])

    # 3) Relleno: si falta para llegar a top_n, coger lo mejor que quede,
    #    asignando el canal disponible (email preferente, si no WhatsApp).
    if len(seleccion) < top_n:
        for l in candidatos:
            if len(seleccion) >= top_n:
                break
            if l["id"] in usados:
                continue
            if l.get("tiene_email"):
                l["canal"] = "email"
            elif l["canal_pref"] == "whatsapp":   # solo WhatsApp probable
                l["canal"] = "whatsapp"
            else:
                continue
            seleccion.append(l)
            usados.add(l["id"])

    seleccion = seleccion[:config.TOP_N_EXCELENTES]
    usados = {l["id"] for l in seleccion}
    # Sobrante de CALIDAD: candidatos verificados que no entraron hoy. Van a la
    # cola para la proxima ronda (ya tienen canal asignable email/whatsapp).
    sobrante = []
    for l in candidatos:
        if l["id"] in usados:
            continue
        if l.get("tiene_email"):
            l["canal"] = "email"
        elif l["canal_pref"] == "whatsapp":   # solo WhatsApp probable
            l["canal"] = "whatsapp"
        else:
            continue
        sobrante.append(l)
    return seleccion, sobrante


# ===========================================================================
# MAIN
# ===========================================================================
def main():
    force_fresh = os.environ.get("ASTRONEXO_FORCE_FRESH") == "1"
    historial = cargar_historial()
    contactados = core_registro.claves_contactadas()
    en_cooldown = set() if force_fresh else ciudades_en_cooldown()

    # ---------- Etapa 0: COLA (leads verificados de rondas anteriores) ----------
    # Aprovechamos leads buenos ya validados que sobraron, sin re-scrapear.
    if force_fresh:
        de_cola, resto_cola = [], core_registro.cargar_cola()
        log.info("Modo premium: descubrimiento fresco obligatorio; la cola no evita el scraping.")
    else:
        de_cola, resto_cola = core_registro.consumir_de_cola(
            historial, contactados, config.TOP_N_EXCELENTES)
    if de_cola:
        log.info("Etapa 0 - COLA: %d leads ya verificados reutilizados (envio mas rapido).",
                 len(de_cola))

    # Si la cola ya llena el cupo del dia, no hace falta scrapear: enviamos rapido.
    if len(de_cola) >= config.TOP_N_EXCELENTES:
        excelentes = de_cola[:config.TOP_N_EXCELENTES]
        escribir_json(SALIDA, excelentes)
        core_registro.guardar_cola(resto_cola)
        historial |= {l["id"] for l in excelentes}
        guardar_historial(historial)
        log.info("Cupo del dia (%d) cubierto con la COLA. Sin scraping hoy. "
                 "Siguiente: python 2_generar_mensajes_y_panel.py", config.TOP_N_EXCELENTES)
        return

    ciudades = [c for c in config.ciudades_de_hoy() if c not in en_cooldown]
    if not ciudades:
        if de_cola:
            # Hay cola pero todas las ciudades en cooldown: usamos lo que haya en cola.
            excelentes = de_cola
            escribir_json(SALIDA, excelentes)
            core_registro.guardar_cola(resto_cola)
            historial |= {l["id"] for l in excelentes}
            guardar_historial(historial)
            log.info("Ciudades en cooldown; uso %d leads de la cola. "
                     "Siguiente: python 2_generar_mensajes_y_panel.py", len(excelentes))
            return
        log.info("Todas las ciudades de hoy estan en cooldown (rascadas hace < %d dias) "
                 "y la cola esta vacia. Nada que hacer; vuelve manana.",
                 config.COOLDOWN_CIUDAD_DIAS)
        return
    log.info("Ciudades de hoy: %s", ", ".join(ciudades))

    # ---------- Etapa 1: CRUDO ----------
    crudos = {}
    for ciudad in ciudades:
        bbox = geocodificar(ciudad)
        if not bbox:
            log.info("   x Salto %s (sin bbox)", ciudad)
            continue
        log.info("-> Consultando Overpass para %s ...", ciudad)
        resp = core_red.post_mirrors(config.OVERPASS_URLS, construir_query(bbox), ua=config.USER_AGENT)
        if not resp:
            log.info("   x Overpass no respondio para %s", ciudad)
            continue
        try:
            import json as _json
            elementos = _json.loads(resp).get("elements", [])
        except Exception as e:
            log.warning("   x JSON invalido para %s: %s", ciudad, e)
            continue
        nuevos = 0
        for el in elementos:
            lead = extraer(el, ciudad)
            if not lead:
                continue
            clave = (lead["nombre"].lower(), lead.get("ciudad", "").lower())
            if clave not in crudos:
                crudos[clave] = lead
                nuevos += 1
        log.info("   + %d negocios de %d elementos", nuevos, len(elementos))

        for ld in buscar_en_duckduckgo(ciudad):
            c = (ld["nombre"].lower(), ld["id"])
            crudos.setdefault(c, ld)
        pausa_humana(media=2.0, sigma=0.6, minimo=1.2)

    leads_crudos = list(crudos.values())
    n_crudo = len(leads_crudos)

    # ---------- Etapa 2: UTILES ----------
    utiles = [l for l in leads_crudos if es_util(l, historial, contactados)]

    # LUNES-A-LUNES: si HOY es fin de semana, quedarnos SOLO con negocios que
    # abren/responden sab-dom (hosteleria, estetica, ocio...). No tiene sentido
    # escribir a una oficina B2B cerrada que no leera hasta el lunes.
    if core_throttle.es_fin_de_semana():
        antes = len(utiles)
        utiles = [l for l in utiles if core_validacion.abre_en_finde(l)]
        log.info("Fin de semana: filtrado a %d negocios abiertos finde (de %d).",
                 len(utiles), antes)

    n_util = len(utiles)

    # Verificar que la web carga HOY (Scrapling) y sacar email si lo expone.
    enriquecer_webs(utiles)

    # Para los B2B con web pero sin email, buscar su email de contacto real.
    core_fuentes.enriquecer_email_b2b(utiles)

    # Re-asignar flag de email tras enriquecer.
    for l in utiles:
        l["tiene_email"] = bool(l.get("email"))

    # FRESCURA/CALIDAD: descartar basura antes de puntuar.
    #  - email: formato valido (verify SMTP se hace solo a los finalistas, es lento).
    #  - telefono: formato plausible.
    #  - web caida + sin tel + sin email -> probablemente cerrado: fuera.
    utiles = [l for l in utiles if _contactable_basico(l)]
    escribir_json(FRESH_CANDIDATES, utiles)
    log.info("Candidatos frescos para embudo premium: %d -> %s",
             len(utiles), FRESH_CANDIDATES.name)

    # ---------- Etapa 3: EXCELENTES ----------
    # Reservamos hueco para los que ya vienen de la cola, y completamos scrapeando.
    hueco = max(0, config.TOP_N_EXCELENTES - len(de_cola))
    seleccionados, sobrante = seleccionar_excelentes(utiles)

    # Combinar: primero la cola (ya verificada), luego los nuevos hasta llenar.
    excelentes = (de_cola + seleccionados)[:config.TOP_N_EXCELENTES]

    # Verificacion de buzon (DNS) SOLO de los finalistas de canal email.
    excelentes = _verificar_buzones(excelentes)
    n_exc = len(excelentes)

    escribir_json(SALIDA, excelentes)

    # SOBRANTE -> cola: los nuevos buenos que no entraron + lo que quedaba en cola.
    ids_usados = {l["id"] for l in excelentes}
    nuevos_no_usados = [l for l in seleccionados + sobrante if l["id"] not in ids_usados]
    core_registro.guardar_cola(resto_cola + nuevos_no_usados)

    # Actualizar historial y cooldown de ciudades.
    historial |= {l["id"] for l in excelentes}
    guardar_historial(historial)
    marcar_ciudades_rascadas(ciudades)

    n_email = sum(1 for l in excelentes if l["canal"] == "email")
    n_wpp = sum(1 for l in excelentes if l["canal"] == "whatsapp")
    sin_web = sum(1 for l in excelentes if l.get("web_estado") in ("sin_web", "caida"))

    log.info("\n================ EMBUDO DE CALIDAD ================")
    log.info("Etapa 1 - CRUDO (todo lo encontrado):     %d", n_crudo)
    log.info("Etapa 2 - UTILES (contactables, nuevos):  %d  (descartados %d)", n_util, n_crudo - n_util)
    log.info("Etapa 3 - EXCELENTES (top por score):     %d  (descartados %d)", n_exc, n_util - n_exc)
    log.info("---------------------------------------------------")
    log.info("  Canal EMAIL:     %d (~%d%%)", n_email, round(100 * n_email / max(1, n_exc)))
    log.info("  Canal WHATSAPP:  %d (~%d%%)", n_wpp, round(100 * n_wpp / max(1, n_exc)))
    log.info("  Sin web / caida (mas faciles de cerrar): %d", sin_web)
    log.info("Guardado en: %s", SALIDA.name)
    log.info("Siguiente paso:  python 2_generar_mensajes_y_panel.py")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log.info("\nInterrumpido.")
        sys.exit(1)
