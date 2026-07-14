# -*- coding: utf-8 -*-
"""
TANDA DE WHATSAPP STANDALONE (segura para correr EN PARALELO con el envio de emails).

Manda las tarjetas de WhatsApp a Telegram y escucha tus pulsaciones. Al tocar 💬
te llega el link wa.me con el mensaje escrito. Pensado para lanzarlo a la vez que
los emails automaticos, asi no pierdes tiempo: mientras salen los correos, tu ya
vas mandando WhatsApps.

SEGURIDAD ANTI-PISADO: como el envio de emails tambien toca pipeline.json, aqui
NO mantenemos el pipeline en memoria y lo reescribimos entero (eso pisaria los
cambios de los emails). En su lugar: re-leemos el pipeline justo antes de cada
cambio, actualizamos SOLO el lead tocado por su id, y reescribimos. Es la forma
de que dos procesos convivan sin corromper datos.
"""
import html as _html
import sys
import urllib.parse
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_PADRE = str(AQUI.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

from core_io import escribir_json, leer_json
from core_log import log
from core_validacion import tiene_whatsapp_probable
import telegram_center as tg

from base import PIPELINE, WA_ENVIADOS as _WA_BASE
WA_ENVIADOS = _WA_BASE   # control del tope diario

# Tope de WhatsApp NUEVOS al dia. Mas de 10 desde un numero personal a desconocidos
# arriesga el baneo del numero de Alex. WhatsApp es sensible: pocos y buenos.
WHATSAPP_MAX_DIA = 10


def _wa_link(tel, texto):
    d = "".join(c for c in str(tel) if c.isdigit())
    # safe='' codifica TODO (apostrofes, parentesis...). Sin esto, Telegram corta
    # la deteccion del link en el primer caracter raro y el link queda roto.
    return f"https://wa.me/{d}?text={urllib.parse.quote(texto, safe='')}"


# Mejor franja para contactar un negocio por pais (hora LOCAL del lead). Evita
# primera hora (saturados), mediodia (comida) y fuera de horario. Martes-jueves
# son los mejores dias en B2B.
_MEJOR_HORA = {
    "34": "10:00-11:30 o 16:30-18:00 (España)",      # ES
    "351": "10:00-12:00 o 15:00-17:00 (Portugal)",   # PT
    "33": "09:30-11:30 (Francia, evita 12-14h comida larga)",
    "39": "10:00-12:00 o 15:00-17:00 (Italia)",
    "49": "09:00-11:00 (Alemania, son muy de mañana)",
    "44": "09:30-11:30 o 14:00-16:00 (UK)",
    "31": "09:00-11:00 (Países Bajos)",
    "1":  "10:00-11:30 hora local (USA/Canadá)",
}


def _mejor_hora(tel):
    d = "".join(c for c in str(tel) if c.isdigit())
    for pref in sorted(_MEJOR_HORA, key=len, reverse=True):
        if d.startswith(pref):
            return _MEJOR_HORA[pref]
    return "10:00-12:00 hora local del negocio"


def _actualizar_lead(lead_id, nuevo_estado, marca_wa=False):
    """Re-lee el pipeline, cambia SOLO ese lead y reescribe. Asi no pisa los
    cambios que el proceso de emails haya hecho mientras tanto."""
    pipeline = leer_json(PIPELINE, [])
    for l in pipeline:
        if l.get("id") == lead_id:
            l["ht_estado"] = nuevo_estado
            if marca_wa:
                l["ht_whatsapp_hecho"] = True
            break
    escribir_json(PIPELINE, pipeline)


def main(segundos_escucha=600):
    pipeline = leer_json(PIPELINE, [])
    # candidatos: SOLO MOVILES de paises con WhatsApp (no fijos: un fijo no tiene
    # WhatsApp y "el numero no existe" al abrir el chat). tiene_whatsapp_probable
    # ya descarta fijos (ES: empieza por 9), +1 USA, y paises sin WhatsApp.
    cand = []
    descartados_fijo = 0
    for l in pipeline:
        if (l.get("ht_msg", {}).get("whatsapp")
                and l.get("ht_estado") not in ("descartado",)
                and not l.get("ht_whatsapp_hecho")):
            if l.get("telefono") and tiene_whatsapp_probable(l["telefono"]):
                cand.append(l)
            elif l.get("telefono"):
                descartados_fijo += 1
    if descartados_fijo:
        log.info("WhatsApp: %d descartados por ser fijo o pais sin WhatsApp.", descartados_fijo)

    # V2: tope POR SESION (cada tanda hasta SESION_WHATSAPP). Aviso si el dia
    # acumula mucho, porque WhatsApp banea numeros — pero la decision es de Alex.
    import datetime as _dt
    hoy = _dt.date.today().isoformat()
    wa_log = leer_json(WA_ENVIADOS, {})
    hechos_hoy = sum(1 for v in wa_log.values() if v == hoy)
    from sesion import SESION_WHATSAPP
    cupo = SESION_WHATSAPP
    if hechos_hoy >= 20:
        tg.enviar_texto(f"⚠️ Llevas {hechos_hoy} WhatsApp hoy. Por encima de ~20/día "
                        f"desde un número personal el riesgo de baneo es real. "
                        f"Te aviso, tú decides.")
    cand = cand[:cupo]

    if not cand:
        tg.enviar_texto("📭 No hay WhatsApp válidos (móviles reales) pendientes. "
                        "Los fijos van solo por email.")
        log.info("Sin WhatsApp móviles pendientes.")
        return

    tg.enviar_texto(f"💬 <b>TANDA DE WHATSAPP — {len(cand)} listos.</b>\n"
                    f"(Los emails siguen saliendo en paralelo.) Pulsa 💬 y se abre "
                    f"WhatsApp con el mensaje escrito. 🗑 para saltar.")
    por_id = {}
    import time
    for i, l in enumerate(cand, 1):
        msg = l.get("ht_msg", {})
        tel = l.get("telefono_visible") or l.get("telefono", "")
        aud = l.get("ht_audit", {})
        wa_txt = msg.get("whatsapp", "")
        link = _wa_link(l.get("telefono"), wa_txt)
        # Escapamos TODO el contenido dinamico (nombres, mensajes, ticket) para que
        # un '<5' u otro caracter no rompa el parser HTML de Telegram. El link va al
        # final, en texto plano, para que se pueda tocar directamente.
        e = _html.escape
        hora = _mejor_hora(l.get("telefono"))
        # El link va como HIPERVINCULO HTML (<a href>): asi Telegram lo abre entero
        # siempre, sin depender de la auto-deteccion (que se rompe con %XX raros).
        texto = (f"<b>[{i}/{len(cand)}] {e(l.get('nombre',''))}</b> · 💬 WHATSAPP\n"
                 f"🏷 {e(l.get('nicho',''))}  |  💶 {e(aud.get('servicio_nombre') or aud.get('ticket',''))}\n"
                 f"📞 {e(tel)}\n"
                 f"⏰ Mejor hora: {e(hora)}\n\n{e(wa_txt)}\n\n"
                 f"👉 <a href=\"{e(link)}\">TOCA AQUÍ PARA ABRIR WHATSAPP CON EL MENSAJE</a>")
        r = tg._post("sendMessage", {
            "chat_id": tg.CHAT,
            "text": texto,
            "parse_mode": "HTML", "disable_web_page_preview": True})
        if r.get("ok"):
            wa_log[l.get("id")] = hoy   # cuenta para el tope diario
        # marcamos como hecho al mandar el link (tu lo envias con un toque)
        _actualizar_lead(l.get("id"), "enviado", marca_wa=True)
        time.sleep(0.5)
    escribir_json(WA_ENVIADOS, wa_log)

    restante = max(0, WHATSAPP_MAX_DIA - sum(1 for v in wa_log.values() if v == hoy))
    tg.enviar_texto(f"✅ <b>{len(cand)} WhatsApp listos arriba.</b> Toca el link de cada "
                    f"uno y se abre WhatsApp con el mensaje escrito. (Quedan {restante} hoy "
                    f"del tope de {WHATSAPP_MAX_DIA} para no arriesgar el número.)")
    log.info("Tanda WhatsApp terminada (%d links enviados, quedan %d hoy).", len(cand), restante)


if __name__ == "__main__":
    main()
