# -*- coding: utf-8 -*-
"""
CENTRO DE MANDO TELEGRAM (aprobacion humana del 10%).

Funciones:
  - enviar_digest(campana): manda a tu Telegram los mejores leads auditados, con
    el mensaje ya redactado y botones [Aprobar email] [Aprobar WhatsApp] [Descartar].
  - escuchar(campana, on_cambio): hace polling de getUpdates y procesa tus pulsaciones
    de boton, marcando cada lead como aprobado/descartado en la campana.

Todo gratis (API de bots de Telegram). Si el token no esta, degrada a "modo consola"
(imprime el digest por pantalla) sin romper el flujo.

El estado de aprobacion se guarda en el propio lead:
  lead["ht_estado"] in {"propuesto","aprobado_email","aprobado_whatsapp","descartado","enviado"}
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

_PADRE = str(Path(__file__).resolve().parent.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

import secreto
from core_io import escribir_json, leer_json

try:
    from core_log import log
except Exception:  # pragma: no cover
    import logging
    log = logging.getLogger("telegram")

_CREDS = secreto.cargar()
TOKEN = _CREDS.get("TELEGRAM_BOT_TOKEN", "")
CHAT = _CREDS.get("TELEGRAM_CHAT_ID", "")
API = f"https://api.telegram.org/bot{TOKEN}"

from base import DATA as _DATA
OFFSET_FILE = _DATA / "telegram_offset.json"


def disponible():
    return bool(TOKEN and CHAT)


def _post(metodo, payload, timeout=20):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(f"{API}/{metodo}", data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        log.warning("Telegram %s HTTP %s: %s", metodo, e.code, e.read()[:200])
    except Exception as e:
        log.warning("Telegram %s fallo: %s", metodo, e)
    return {"ok": False}


def _get(metodo, params=None, timeout=35):
    url = f"{API}/{metodo}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        log.warning("Telegram %s fallo: %s", metodo, e)
        return {"ok": False}


def enviar_texto(texto):
    if not disponible():
        print("[TELEGRAM-OFF]", texto)
        return None
    return _post("sendMessage", {"chat_id": CHAT, "text": texto,
                                 "parse_mode": "HTML", "disable_web_page_preview": True})


def _tarjeta(lead, i, total):
    nombre = lead.get("nombre", "?")
    aud = lead.get("ht_audit", {})
    msg = lead.get("ht_msg", {})
    perfil = lead.get("ht_perfil", {}) or {}
    web = lead.get("web", "")
    tel = lead.get("telefono_visible") or lead.get("telefono", "")
    email = lead.get("email", "")
    que_hace = perfil.get("que_hace", "")
    linea_perfil = f"🏢 <i>{que_hace[:160]}</i>\n" if que_hace else ""
    txt = (
        f"<b>[{i}/{total}] {nombre}</b>  ·  dolor {aud.get('score_dolor','?')}\n"
        f"🏷 {lead.get('nicho','')}  |  💶 {aud.get('ticket','')}\n"
        f"{linea_perfil}"
        f"🔎 <i>{aud.get('evidencia','')}</i>\n"
        f"🌐 {web}\n"
        f"📞 {tel or '—'}   ✉️ {email or '—'}\n\n"
        f"<b>EMAIL</b> — {msg.get('asunto','')}\n{msg.get('email','')}\n\n"
        f"<b>WHATSAPP</b>\n{msg.get('whatsapp','')}"
    )
    return txt[:4000]


def _teclado(lead_id):
    return {"inline_keyboard": [[
        {"text": "✅ Email", "callback_data": f"ok_email|{lead_id}"},
        {"text": "💬 WhatsApp", "callback_data": f"ok_wa|{lead_id}"},
        {"text": "🗑 Descartar", "callback_data": f"no|{lead_id}"},
    ]]}


def _teclado_email(lead_id):
    return {"inline_keyboard": [[
        {"text": "✅ Enviar email", "callback_data": f"ok_email|{lead_id}"},
        {"text": "🗑 Saltar", "callback_data": f"no|{lead_id}"},
    ]]}


def _teclado_wa(lead_id):
    return {"inline_keyboard": [[
        {"text": "💬 Marcar WhatsApp", "callback_data": f"ok_wa|{lead_id}"},
        {"text": "🗑 Saltar", "callback_data": f"no|{lead_id}"},
    ]]}


def _tarjeta_email(lead, i, total):
    nombre = lead.get("nombre", "?")
    aud = lead.get("ht_audit", {})
    msg = lead.get("ht_msg", {})
    perfil = lead.get("ht_perfil", {}) or {}
    que = perfil.get("que_hace", "")
    linea = f"🏢 <i>{que[:140]}</i>\n" if que else ""
    return (
        f"<b>[{i}/{total}] {nombre}</b>  ·  ✉️ EMAIL\n"
        f"🏷 {lead.get('nicho','')}  |  💶 {aud.get('servicio_nombre') or aud.get('ticket','')}\n"
        f"{linea}"
        f"✉️ {lead.get('email','—')}\n\n"
        f"<b>ASUNTO:</b> {msg.get('asunto','')}\n\n{msg.get('email','')}"
    )[:4000]


def _tarjeta_wa(lead, i, total):
    nombre = lead.get("nombre", "?")
    aud = lead.get("ht_audit", {})
    msg = lead.get("ht_msg", {})
    tel = lead.get("telefono_visible") or lead.get("telefono", "")
    return (
        f"<b>[{i}/{total}] {nombre}</b>  ·  💬 WHATSAPP\n"
        f"🏷 {lead.get('nicho','')}  |  💶 {aud.get('servicio_nombre') or aud.get('ticket','')}\n"
        f"📞 {tel or '—'}\n\n{msg.get('whatsapp','')}"
    )[:4000]


def enviar_tanda_email(leads, on_accion=None, segundos_escucha=600):
    """TANDA 1: solo emails. Una tarjeta por lead con [✅ Enviar email] [🗑].
    Al pulsar ✅, on_accion envia el email al momento. Devuelve nº de tarjetas."""
    cand = [l for l in leads if l.get("ht_estado") == "propuesto" and l.get("email")]
    if not cand:
        enviar_texto("📭 No hay emails nuevos en esta tanda.")
        return 0, 0
    enviar_texto(f"📨 <b>TANDA DE EMAILS — {len(cand)} listos.</b>\n"
                 f"Pulsa ✅ en cada uno y se envía al momento. 🗑 para saltar.")
    por_id = {}
    n = 0
    for i, l in enumerate(cand, 1):
        if not disponible():
            print(_tarjeta_email(l, i, len(cand)))
            n += 1
            continue
        r = _post("sendMessage", {
            "chat_id": CHAT, "text": _tarjeta_email(l, i, len(cand)),
            "parse_mode": "HTML", "disable_web_page_preview": True,
            "reply_markup": _teclado_email(l.get("id", str(i)))})
        if r.get("ok"):
            n += 1
            por_id[l.get("id")] = l
        time.sleep(0.4)
    decisiones = procesar_pulsaciones(por_id, segundos=segundos_escucha, on_accion=on_accion)
    return n, decisiones


def enviar_tanda_whatsapp(leads, on_accion=None, segundos_escucha=400):
    """TANDA 2: solo WhatsApp. Una tarjeta por lead con [💬 Marcar WhatsApp] [🗑].
    Al pulsar 💬, on_accion manda el link wa.me con el texto puesto."""
    cand = [l for l in leads if l.get("ht_estado") == "propuesto" and l.get("telefono")]
    if not cand:
        enviar_texto("📭 No hay WhatsApp nuevos en esta tanda.")
        return 0, 0
    enviar_texto(f"💬 <b>TANDA DE WHATSAPP — {len(cand)} listos.</b>\n"
                 f"Pulsa 💬 y te llega el link: lo tocas y se abre WhatsApp con el "
                 f"mensaje escrito. 🗑 para saltar.")
    por_id = {}
    n = 0
    for i, l in enumerate(cand, 1):
        if not disponible():
            print(_tarjeta_wa(l, i, len(cand)))
            n += 1
            continue
        r = _post("sendMessage", {
            "chat_id": CHAT, "text": _tarjeta_wa(l, i, len(cand)),
            "parse_mode": "HTML", "disable_web_page_preview": True,
            "reply_markup": _teclado_wa(l.get("id", str(i)))})
        if r.get("ok"):
            n += 1
            por_id[l.get("id")] = l
        time.sleep(0.4)
    decisiones = procesar_pulsaciones(por_id, segundos=segundos_escucha, on_accion=on_accion)
    return n, decisiones


def _teclado_seguimiento(lead_id):
    return {"inline_keyboard": [[
        {"text": "💰 Respondió", "callback_data": f"resp|{lead_id}"},
        {"text": "😴 No respondió", "callback_data": f"noresp|{lead_id}"},
    ]]}


def enviar_seguimiento(leads):
    """Tarjetas de seguimiento para leads ya ENVIADOS: marca con un boton si el
    negocio respondio (sobre todo WhatsApp, que no podemos leer automaticamente).
    Al pulsar 💰, el sistema genera la propuesta personalizada al instante."""
    enviados = [l for l in leads if l.get("ht_estado") == "enviado"]
    if not enviados:
        return 0
    enviar_texto(f"📋 <b>Seguimiento de {len(enviados)} contactados.</b>\n"
                 f"Cuando alguno te conteste (WhatsApp o email), pulsa 💰 y te "
                 f"genero la propuesta personalizada al momento.")
    n = 0
    for l in enviados:
        tel = l.get("telefono_visible") or l.get("telefono", "")
        r = _post("sendMessage", {
            "chat_id": CHAT,
            "text": (f"<b>{l.get('nombre')}</b>\n"
                     f"📞 {tel or '—'}  ✉️ {l.get('email') or '—'}\n"
                     f"Enviado: {l.get('ht_creado','')}  ·  "
                     f"{l.get('ht_audit',{}).get('ticket','')}"),
            "parse_mode": "HTML",
            "reply_markup": _teclado_seguimiento(l.get("id", ""))})
        if r.get("ok"):
            n += 1
        time.sleep(0.4)
    return n


def enviar_digest(leads, reenviar=False):
    """Manda una tarjeta por lead con botones. Cada tarjeta va UNA sola vez al
    movil (marca ht_digest_ts) salvo reenviar=True. Devuelve cuantas se enviaron."""
    propuestos = [l for l in leads if l.get("ht_estado") == "propuesto"
                  and (reenviar or not l.get("ht_digest_ts"))]
    if not propuestos:
        enviar_texto("No hay leads nuevos high-ticket que aprobar en esta tanda.")
        return 0
    enviar_texto(f"🚀 <b>{len(propuestos)} leads high-ticket listos para revisar.</b>\n"
                 f"Pulsa el boton de cada uno. (✅ marca para enviar por email, "
                 f"💬 por WhatsApp, 🗑 descarta.)")
    n = 0
    for i, lead in enumerate(propuestos, 1):
        if not disponible():
            print(_tarjeta(lead, i, len(propuestos)))
            print("-" * 60)
            n += 1
            continue
        r = _post("sendMessage", {
            "chat_id": CHAT, "text": _tarjeta(lead, i, len(propuestos)),
            "parse_mode": "HTML", "disable_web_page_preview": True,
            "reply_markup": _teclado(lead.get("id", str(i)))})
        if r.get("ok"):
            n += 1
            lead["ht_digest_ts"] = time.strftime("%Y-%m-%d %H:%M")
        time.sleep(0.4)  # respeta rate-limit de Telegram
    return n


def _cargar_offset():
    d = leer_json(OFFSET_FILE, {})
    return d.get("offset", 0)


def _guardar_offset(o):
    escribir_json(OFFSET_FILE, {"offset": o})


def procesar_pulsaciones(leads_por_id, segundos=60, on_accion=None):
    """Escucha botones durante `segundos` y actualiza ht_estado de cada lead.
    Si se pasa on_accion(accion, lead) -> texto, se ejecuta tras el cambio de
    estado (p.ej. ENVIAR el email al momento) y su texto se muestra como toast.
    Devuelve numero de decisiones tomadas. No bloquea para siempre."""
    if not disponible():
        return 0
    offset = _cargar_offset()
    fin = time.time() + segundos
    decisiones = 0
    while time.time() < fin:
        r = _get("getUpdates", {"offset": offset + 1, "timeout": 20})
        if not r.get("ok"):
            time.sleep(2)
            continue
        for upd in r.get("result", []):
            offset = max(offset, upd["update_id"])
            cb = upd.get("callback_query")
            if not cb:
                continue
            data = cb.get("data", "")
            try:
                accion, lead_id = data.split("|", 1)
            except ValueError:
                continue
            lead = leads_por_id.get(lead_id)
            if lead:
                if accion == "ok_email":
                    lead["ht_estado"] = "aprobado_email"
                    resp = "✅ Marcado para EMAIL"
                elif accion == "ok_wa":
                    lead["ht_estado"] = "aprobado_whatsapp"
                    resp = "💬 Marcado para WHATSAPP"
                elif accion == "resp":
                    lead["ht_estado"] = "respondio"
                    resp = "💰 ¡Respondió! Generando propuesta..."
                elif accion == "noresp":
                    lead["ht_estado"] = "enviado"  # sigue en seguimiento
                    resp = "😴 Anotado, sigue en seguimiento"
                else:
                    lead["ht_estado"] = "descartado"
                    resp = "🗑 Descartado"
                decisiones += 1
                if on_accion:
                    try:
                        extra = on_accion(accion, lead)
                        if extra:
                            resp = extra
                    except Exception as e:
                        log.warning("on_accion fallo: %s", e)
            else:
                resp = "Lead no encontrado"
            _post("answerCallbackQuery", {"callback_query_id": cb["id"], "text": resp})
        _guardar_offset(offset)
    return decisiones


if __name__ == "__main__":
    print("disponible:", disponible(), "| chat:", CHAT)
    enviar_texto("Test desde telegram_center.py ✅")
