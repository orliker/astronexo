# -*- coding: utf-8 -*-
"""
GENERADOR DE WHATSAPP NUEVOS — consigue N leads con MOVIL REAL nunca contactados,
los investiga, redacta su mensaje y manda los links listos a Telegram.

Uso:  python highticket/wa_nuevos.py [cuantos]   (por defecto 10)

A diferencia de la ronda completa, este script va DIRECTO a por moviles:
filtra la mina por tiene_whatsapp_probable, descarta ya contactados, audita la
web (viva), investiga + redacta (IA con fallback), y manda el link garantizado
(hipervinculo HTML + texto 100% codificado). Respeta el tope diario de WhatsApp.
"""
import html as _h
import sys
import time
import urllib.parse
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_PADRE = str(AQUI.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)
sys.path.insert(0, str(AQUI))

import config
from core_io import escribir_json, leer_json
from core_log import log
from core_validacion import tiene_whatsapp_probable

from auditor import auditar_lead
from investigador import investigar
from redactor import redactar
from tanda_whatsapp import WHATSAPP_MAX_DIA, _mejor_hora
import telegram_center as tg

from base import PIPELINE, WA_ENVIADOS as _WA_BASE, ENVIADOS as _ENV_BASE
WA_ENVIADOS = _WA_BASE
NICHOS_HT = {n for n, v in config.NICHOS.items() if v.get("weight", 0) >= 6}


def _candidatos_movil():
    """Leads de la mina con movil real, nunca contactados ni en pipeline."""
    leads = list(leer_json(AQUI.parent / "leads.json", []) or [])
    cola = leer_json(AQUI.parent / "cola_leads.json", {})
    if isinstance(cola, dict):
        cola = cola.get("leads", [])
    todos = leads + [l for l in cola if isinstance(l, dict)]
    pipe = leer_json(PIPELINE, [])
    ya_ids = {l.get("id") for l in pipe}
    # tambien excluir telefonos ya usados (otra fuente puede repetir numero)
    tels_usados = {"".join(c for c in str(l.get("telefono", "")) if c.isdigit())
                   for l in pipe if l.get("telefono")}
    env = leer_json(_ENV_BASE, {})
    emails_hechos = {e.lower() for e in env.keys()}
    vistos = set()
    cand = []
    for l in todos:
        if l.get("nicho") not in NICHOS_HT or not l.get("web"):
            continue
        tel = l.get("telefono")
        if not tel or not tiene_whatsapp_probable(tel):
            continue
        d = "".join(c for c in str(tel) if c.isdigit())
        if l.get("id") in ya_ids or d in tels_usados or d in vistos:
            continue
        if (l.get("email") or "").lower() in emails_hechos:
            continue
        vistos.add(d)
        cand.append(l)
    # prioridad: peso del nicho, luego score
    cand.sort(key=lambda l: (config.NICHOS.get(l.get("nicho"), {}).get("weight", 0),
                             l.get("score", 0)), reverse=True)
    return cand


def main(objetivo=10):
    import datetime as _dt
    hoy = _dt.date.today().isoformat()
    wa_log = leer_json(WA_ENVIADOS, {})
    hechos_hoy = sum(1 for v in wa_log.values() if v == hoy)
    cupo = max(0, WHATSAPP_MAX_DIA - hechos_hoy)
    objetivo = min(objetivo, cupo)
    if objetivo <= 0:
        tg.enviar_texto(f"🛑 Tope de WhatsApp de hoy alcanzado ({WHATSAPP_MAX_DIA}).")
        return

    cand = _candidatos_movil()
    log.info("Buscando %d WhatsApp nuevos entre %d candidatos con movil...",
             objetivo, len(cand))
    tg.enviar_texto(f"🔎 Buscando {objetivo} WhatsApp nuevos (negocios nunca "
                    f"contactados, móvil real)... te los mando en cuanto salgan.")

    pipeline = leer_json(PIPELINE, [])
    logrados = 0
    for l in cand:
        if logrados >= objetivo:
            break
        try:
            aud = auditar_lead(l)
        except Exception as e:
            log.warning("auditoria fallo %s: %s", l.get("nombre"), e)
            continue
        if not aud.get("signals", {}).get("web_ok"):
            continue   # web caida: fuera
        if aud.get("score_dolor", 0) < 50:
            continue
        try:
            perfil = investigar(l)
        except Exception:
            perfil = {}
        try:
            msg = redactar(l, aud, perfil)
        except Exception as e:
            log.warning("redaccion fallo %s: %s", l.get("nombre"), e)
            continue
        if not msg.get("whatsapp"):
            continue
        # elegir servicio para el ticket
        try:
            from catalogo import elegir_servicio
            clave_sv, sv = elegir_servicio(l, aud, perfil)
            aud["servicio"] = clave_sv
            aud["servicio_nombre"] = sv["nombre"]
            aud["ticket"] = sv["precio"]
        except Exception:
            pass

        entrada = dict(l)
        entrada["ht_audit"] = aud
        entrada["ht_perfil"] = perfil
        entrada["ht_msg"] = msg
        entrada["ht_estado"] = "enviado"
        entrada["ht_whatsapp_hecho"] = True
        entrada["ht_creado"] = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        pipeline.append(entrada)
        escribir_json(PIPELINE, pipeline)

        wa = msg["whatsapp"]
        d = "".join(c for c in str(l["telefono"]) if c.isdigit())
        link = f"https://wa.me/{d}?text={urllib.parse.quote(wa, safe='')}"
        tel_vis = l.get("telefono_visible") or l["telefono"]
        logrados += 1
        texto = (f"<b>[{logrados}/{objetivo}] {_h.escape(l.get('nombre',''))}</b> · 💬\n"
                 f"🏷 {_h.escape(l.get('nicho',''))}  |  💶 {_h.escape(aud.get('ticket',''))}\n"
                 f"📞 {_h.escape(tel_vis)} · ⏰ {_h.escape(_mejor_hora(l['telefono']))}\n\n"
                 f"{_h.escape(wa)}\n\n"
                 f"👉 <a href=\"{_h.escape(link)}\">TOCA AQUÍ PARA ABRIR WHATSAPP</a>")
        r = tg._post("sendMessage", {"chat_id": tg.CHAT, "text": texto,
                                     "parse_mode": "HTML",
                                     "disable_web_page_preview": True})
        if r.get("ok"):
            wa_log[l.get("id")] = hoy
            escribir_json(WA_ENVIADOS, wa_log)
        log.info("  WA nuevo %d/%d: %s (%s)", logrados, objetivo,
                 l.get("nombre"), tel_vis)
        time.sleep(0.5)

    tg.enviar_texto(f"✅ <b>{logrados} WhatsApp nuevos listos.</b> Todos de negocios "
                    f"nunca contactados, con móvil real y web viva.")
    log.info("WhatsApp nuevos generados: %d/%d", logrados, objetivo)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    main(n)
