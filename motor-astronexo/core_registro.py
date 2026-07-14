# -*- coding: utf-8 -*-
"""
MEMORIA del Motor AstroNexo: cola de leads sobrantes + registro de contactos.

1) COLA DE LEADS (cola_leads.json):
   El scraper a veces encuentra y VERIFICA mas leads buenos de los que caben en
   el cupo diario (120-165). En vez de tirarlos, los guardamos aqui ya validados.
   La siguiente ejecucion los usa PRIMERO (sin re-scrapear ni re-verificar), asi
   el motor va mas rapido y aprovecha el trabajo ya hecho.

2) REGISTRO DE CONTACTOS (contactos.json):
   Historial PERMANENTE de a quien se contacto DE VERDAD (email/WhatsApp enviado),
   por que canal, cuando, y su estado (respondio / no / interesado / descartado).
   Sirve para: no repetir contacto, y saber que negocios funcionan.

Ambos ficheros usan escritura atomica (core_io) para no corromperse.
"""
import datetime as _dt
import os
import re
from pathlib import Path

from core_io import leer_json, escribir_json
from core_log import log

AQUI = Path(__file__).parent
_SCOPE = re.sub(r"[^a-z0-9_-]+", "", os.environ.get("ASTRONEXO_CAMPAIGN_SCOPE", "").lower())
_SUFFIX = f"_{_SCOPE}" if _SCOPE else ""
COLA = AQUI / f"cola_leads{_SUFFIX}.json"
CONTACTOS = AQUI / "contactos.json"

# Caducidad de la cola: un lead verificado deja de ser "fresco" pasados N dias
# (su web pudo cambiar, pudo cerrar). Pasado eso, se re-verifica.
COLA_FRESCA_DIAS = 5


# ===========================================================================
# COLA DE LEADS SOBRANTES (verificados y buenos, aun sin contactar)
# ===========================================================================
def cargar_cola():
    """Devuelve la lista de leads en cola que siguen FRESCOS (no caducados)."""
    data = leer_json(COLA, {}) or {}
    leads = data.get("leads", [])
    sello = data.get("guardado_en", "")
    if sello:
        try:
            dias = (_dt.date.today() - _dt.date.fromisoformat(sello[:10])).days
            if dias > COLA_FRESCA_DIAS:
                log.info("Cola de leads caducada (%d dias). Se ignora y re-scrapea.", dias)
                return []
        except ValueError:
            pass
    return leads


def guardar_cola(leads):
    """Guarda los leads sobrantes verificados para la proxima ejecucion."""
    escribir_json(COLA, {
        "guardado_en": _dt.datetime.now().isoformat(timespec="seconds"),
        "leads": leads,
    })
    if leads:
        log.info("Cola: guardados %d leads verificados para la proxima ronda.", len(leads))


def consumir_de_cola(historial, contactados, n):
    """Saca hasta n leads de la cola que NO esten ya en historial ni contactados.
    Devuelve (usados, resto_que_sigue_en_cola)."""
    cola = cargar_cola()
    usables, resto = [], []
    for l in cola:
        idd = l.get("id", "")
        clave_contacto = l.get("email") or l.get("telefono") or idd
        if idd in historial or clave_contacto in contactados:
            continue  # ya visto/contactado -> descartar de la cola
        if len(usables) < n:
            usables.append(l)
        else:
            resto.append(l)
    return usables, resto


# ===========================================================================
# REGISTRO DE CONTACTOS (a quien se contacto de verdad)
# ===========================================================================
def cargar_contactos():
    return leer_json(CONTACTOS, {}) or {}


def claves_contactadas():
    """Set de identificadores ya contactados (email o telefono), para no repetir."""
    c = cargar_contactos()
    claves = set()
    for k, v in c.items():
        if k == "_meta":
            continue
        claves.add(k)
        if isinstance(v, dict):
            if v.get("email"):
                claves.add(v["email"])
            if v.get("telefono"):
                claves.add(v["telefono"])
    return claves


def registrar_contacto(lead, canal):
    """Anota que se contacto a este negocio. Idempotente (no duplica)."""
    c = cargar_contactos()
    clave = lead.get("email") or lead.get("telefono") or lead.get("id")
    if not clave:
        return
    if clave in c:
        # Ya estaba: solo actualiza ultimo contacto.
        c[clave]["ultimo_contacto"] = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        c[clave]["veces_contactado"] = c[clave].get("veces_contactado", 1) + 1
    else:
        c[clave] = {
            "nombre": lead.get("nombre", ""),
            "nicho": lead.get("nicho", ""),
            "ciudad": lead.get("ciudad", ""),
            "email": lead.get("email", ""),
            "telefono": lead.get("telefono", ""),
            "canal": canal,
            "primer_contacto": _dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "ultimo_contacto": _dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "veces_contactado": 1,
            "estado": "contactado",   # luego el auto_responder lo cambia a respondio/interesado/no
        }
    escribir_json(CONTACTOS, c)


def marcar_estado(clave, estado):
    """Actualiza el estado de un contacto (respondio / interesado / no / descartado)."""
    c = cargar_contactos()
    if clave in c and isinstance(c[clave], dict):
        c[clave]["estado"] = estado
        c[clave]["actualizado_en"] = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        escribir_json(CONTACTOS, c)


def resumen():
    """Pequeno resumen para el log: cuantos contactados, por estado."""
    c = cargar_contactos()
    items = [v for k, v in c.items() if k != "_meta" and isinstance(v, dict)]
    from collections import Counter
    por_estado = Counter(v.get("estado", "contactado") for v in items)
    return len(items), dict(por_estado)
