# -*- coding: utf-8 -*-
"""
VALIDACION DE FRESCURA Y CALIDAD de leads (anti-basura).

Objetivo: NO contactar negocios cerrados, ni telefonos/correos que ya no existen.
Cada lead pasa por filtros antes de considerarse "contactable de verdad":

  1) Negocio NO cerrado: descarta tags OSM de cierre permanente.
  2) Email con FORMATO valido y no generico-basura (no info@example, no noreply).
  3) Email cuyo DOMINIO puede recibir correo (tiene MX o A en DNS).
  4) Telefono con FORMATO E.164 plausible por pais.
  5) (la verificacion de que la web carga HOY vive en core_scraper.analizar_web)

Sobre el punto 3: comprobamos que el DOMINIO recibe correo (DNS MX/A), que es una
senal fiable. NO sondeamos el buzon concreto por SMTP: aunque suena tentador, los
servidores serios rechazan ese sondeo aunque el buzon exista (anti-harvesting),
lo que daria falsos negativos y tiraria leads buenos. Politica: ante duda, mantener.
Se cachea por dominio para no repetir consultas DNS.
"""
import re
from datetime import datetime, timezone

from core_log import log

# --- import opcional de dnspython (para resolver MX). Si no esta, degradamos. ---
try:
    import dns.resolver as _dns
    _HAS_DNS = True
except Exception:
    _HAS_DNS = False

EMAIL_EXTRACT_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
EMAIL_VALIDATE_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")

# Correos que NO sirven para contactar (genericos, de plantilla, de sistema).
EMAIL_BASURA = (
    "example.", "@example", "sentry.", "wixpress.", "@2x", ".png", ".jpg",
    "your-email", "email@domain", "domain.com", "noreply", "no-reply",
    "donotreply", "mailer-daemon", "postmaster@", "abuse@", "webmaster@test",
)

# Tags OSM que indican negocio CERRADO permanentemente -> descartar.
def negocio_cerrado(tags):
    """True si los tags OSM marcan el negocio como cerrado/abandonado."""
    if not tags:
        return False
    oh = (tags.get("opening_hours", "") or "").lower()
    if "closed" in oh and "off" in oh:
        return True
    # Convencion OSM: prefijo 'disused:' o 'was:' = ya no opera.
    for k in tags:
        if k.startswith("disused:") or k.startswith("was:") or k.startswith("abandoned:") or k.startswith("razed:"):
            return True
    if tags.get("disused") == "yes" or tags.get("abandoned") == "yes":
        return True
    if tags.get("opening_hours") == "closed":
        return True
    return False


# Nichos que TIPICAMENTE abren / responden en fin de semana (B2C de cara al
# publico). Los B2B de oficina (software, agencias, consultoras) NO entran.
NICHOS_FINDE = {
    "restaurante", "cafe_bar", "barberia_peluqueria", "estetica_belleza",
    "tatuaje", "hotel_alojamiento", "gimnasio_academia", "panaderia_floristeria",
    "clinica_medica", "veterinaria",
}
_DAY_CODES = ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")
_DAY_INDEX = {code: index for index, code in enumerate(_DAY_CODES)}
_RULE_RE = re.compile(
    r"^(?P<days>(?:Mo|Tu|We|Th|Fr|Sa|Su)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?"
    r"(?:,(?:Mo|Tu|We|Th|Fr|Sa|Su)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?)*)\s+"
    r"(?P<times>.+)$"
)
_TIME_RE = re.compile(r"^(?P<start>\d{2}:\d{2})-(?P<end>\d{2}:\d{2})$")


def availability_metadata(opening_hours, checked_at=None, source="osm_opening_hours"):
    """Metadata conservadora de apertura para enriquecer leads del scraper."""
    checked = (checked_at or datetime.now(timezone.utc).replace(tzinfo=None)).replace(microsecond=0)
    raw = (opening_hours or "").strip()
    base = {
        "opening_hours_raw": raw,
        "hours_source": source or "",
        "hours_checked_at": checked.isoformat(),
        "opens_saturday": None,
        "opens_sunday": None,
    }
    if not raw:
        return base
    weekend = _weekend_opening_days(raw)
    if weekend is None:
        return base
    base["opens_saturday"] = weekend[5]
    base["opens_sunday"] = weekend[6]
    return base


def _weekend_opening_days(opening_hours):
    if opening_hours == "24/7":
        return {index: True for index in range(7)}

    schedule = {index: False for index in range(7)}
    off_days = set()
    rules = [rule.strip() for rule in opening_hours.split(";") if rule.strip()]
    if not rules:
        return None

    for rule in rules:
        match = _RULE_RE.match(rule)
        if not match:
            return None
        days = _expand_days(match.group("days"))
        if days is None:
            return None
        times = match.group("times").strip()
        if times.lower() == "off":
            for day in days:
                schedule[day] = False
                off_days.add(day)
            continue
        intervals = _parse_intervals(times)
        if intervals is None:
            return None
        for day in days:
            if day in off_days:
                return None
            for start, end in intervals:
                schedule[day] = True
                if start >= end:
                    next_day = (day + 1) % 7
                    if next_day in off_days:
                        return None
                    schedule[next_day] = True
    return schedule


def _expand_days(token):
    days = []
    for part in token.split(","):
        if "-" not in part:
            day = _DAY_INDEX.get(part)
            if day is None:
                return None
            days.append(day)
            continue
        start_code, end_code = part.split("-", 1)
        start = _DAY_INDEX.get(start_code)
        end = _DAY_INDEX.get(end_code)
        if start is None or end is None:
            return None
        if start <= end:
            days.extend(range(start, end + 1))
        else:
            days.extend(range(start, 7))
            days.extend(range(0, end + 1))
    return days


def _parse_intervals(token):
    intervals = []
    for part in token.split(","):
        match = _TIME_RE.match(part.strip())
        if not match:
            return None
        start = _parse_clock(match.group("start"))
        end = _parse_clock(match.group("end"))
        if start is None or end is None or start == end:
            return None
        intervals.append((start, end))
    return intervals


def _parse_clock(token):
    try:
        hour_text, minute_text = token.split(":", 1)
        hour = int(hour_text)
        minute = int(minute_text)
    except ValueError:
        return None
    if hour == 24 and minute == 0:
        return 1440
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        return None
    return hour * 60 + minute


def abre_en_finde(lead):
    """True si el negocio probablemente abre/responde en fin de semana.

    Si hay opening_hours, usa el evaluador conservador y solo acepta sab/dom con
    evidencia de apertura. Si no hay horario, cae al heuristico por nicho.
    """
    oh = (lead.get("opening_hours_raw") or lead.get("horario") or "").strip()
    if oh:
        saturday = lead.get("opens_saturday")
        sunday = lead.get("opens_sunday")
        if saturday is None or sunday is None:
            meta = availability_metadata(
                oh,
                source=lead.get("hours_source") or "opening_hours",
            )
            saturday = meta["opens_saturday"]
            sunday = meta["opens_sunday"]
        return bool(saturday or sunday)
    # Sin horario: decidir por nicho.
    return lead.get("nicho") in NICHOS_FINDE


def email_formato_ok(email):
    """Formato valido y no es un correo basura/generico inutil."""
    if not email:
        return False
    e = email.strip().lower()
    if not EMAIL_VALIDATE_RE.match(e):
        return False
    if any(b in e for b in EMAIL_BASURA):
        return False
    return True


def telefono_ok(tel):
    """Telefono con cantidad de digitos plausible (E.164: 8-15 digitos)."""
    if not tel:
        return False
    digitos = "".join(c for c in str(tel) if c.isdigit())
    return 8 <= len(digitos) <= 15


# Prefijos de pais donde WhatsApp es de uso MASIVO (casi todos los negocios lo
# tienen). En USA/Canada (+1) WhatsApp es raro (usan iMessage/SMS): un numero +1
# casi nunca responde a WhatsApp, asi que NO lo usamos para ese canal.
PREFIJOS_WHATSAPP_COMUN = (
    # Europa
    "351",  # Portugal
    "34",   # Espana
    "39",   # Italia
    "33",   # Francia
    "49",   # Alemania
    "31",   # Holanda
    "44",   # Reino Unido
    "353",  # Irlanda
    "32",   # Belgica
    "41",   # Suiza
    "43",   # Austria
    # Latinoamerica (WhatsApp universal)
    "52",   # Mexico
    "57",   # Colombia
    "54",   # Argentina
    "56",   # Chile
    "51",   # Peru
    "55",   # Brasil
    "598",  # Uruguay
    "506",  # Costa Rica
    "507",  # Panama
    "593",  # Ecuador
    "591",  # Bolivia
    "595",  # Paraguay
    "502",  # Guatemala
    "503",  # El Salvador
    "504",  # Honduras
    "809",  # Republica Dominicana
)


def es_movil(tel):
    """True si el numero parece un MOVIL (no un fijo). Los fijos casi nunca tienen
    WhatsApp, asi que esto evita marcar fijos como canal WhatsApp.
    Reglas por pais (el digito tras el prefijo internacional):
      ES (+34): movil empieza por 6 o 7. Fijo por 8 o 9.
      PT (+351): movil empieza por 9. Fijo por 2 o 3.
      MX (+52): movil suele llevar 1 tras el 52, o el operador; aceptamos.
      Resto Latam/Europa: heuristica permisiva (no descartamos de mas)."""
    d = "".join(c for c in str(tel) if c.isdigit())
    if d.startswith("34"):                 # Espana
        return d[2:3] in ("6", "7")
    if d.startswith("351"):                # Portugal
        return d[3:4] == "9"
    if d.startswith("39"):                 # Italia: movil empieza por 3
        return d[2:3] == "3"
    if d.startswith("33"):                 # Francia: movil 6 o 7
        return d[2:3] in ("6", "7")
    if d.startswith("44"):                 # UK: movil 7
        return d[2:3] == "7"
    # Latam y otros: la mayoria de negocios listan movil; no descartamos.
    return True


def tiene_whatsapp_probable(tel):
    """True si el numero es MOVIL de un pais donde WhatsApp es de uso masivo.
    Descarta: USA/Canada (+1, WhatsApp raro) y FIJOS (no tienen WhatsApp)."""
    if not telefono_ok(tel):
        return False
    d = "".join(c for c in str(tel) if c.isdigit())
    if d.startswith("1"):           # USA/Canada -> WhatsApp poco comun
        return False
    if not any(d.startswith(p) for p in PREFIJOS_WHATSAPP_COMUN):
        return False
    return es_movil(tel)            # ademas debe ser movil, no fijo


# ---------------------------------------------------------------------------
# Verificacion de que el DOMINIO puede recibir correo (MX/A). Cacheada por dominio.
# ---------------------------------------------------------------------------
_CACHE_DOMINIO = {}   # dominio -> True (recibe) | False (muerto)


def dominio_recibe_correo(dominio, timeout=6):
    """True si el dominio tiene servidor de correo (MX o, en su defecto, A).

    Esta es la senal FIABLE para no escribir a correos muertos: si el dominio no
    tiene donde recibir correo, el email esta muerto seguro. (El chequeo RCPT por
    buzon concreto NO es fiable: muchos servidores serios rechazan el sondeo aunque
    el buzon exista -> daria falsos negativos y tiraria leads buenos. Por eso NO lo
    usamos para descartar.)

    Devuelve:
      True  -> el dominio puede recibir correo (MX o A) -> mantener el lead
      False -> el dominio NO tiene MX ni A -> correo muerto seguro -> descartar
    """
    cache = _CACHE_DOMINIO.get(dominio)
    if cache is not None:
        return cache
    if not _HAS_DNS:
        _CACHE_DOMINIO[dominio] = True  # sin DNS no podemos negar -> mantener
        return True
    recibe = False
    try:
        registros = _dns.resolve(dominio, "MX", lifetime=timeout)
        recibe = len(list(registros)) > 0
    except Exception:
        # Sin MX, algunos dominios reciben en su registro A (fallback RFC).
        try:
            _dns.resolve(dominio, "A", lifetime=timeout)
            recibe = True
        except Exception:
            recibe = False
    _CACHE_DOMINIO[dominio] = recibe
    return recibe


def email_contactable(email):
    """True si el email es valido Y su dominio puede recibir correo.

    Politica CONSERVADORA (no tirar leads buenos): descartamos solo cuando es
    seguro que el correo esta muerto = el dominio no tiene MX ni A. El sondeo de
    buzon concreto por SMTP da demasiados falsos negativos, asi que no se usa.
    """
    if not email_formato_ok(email):
        return False
    dominio = email.split("@", 1)[1].lower()
    return dominio_recibe_correo(dominio)
