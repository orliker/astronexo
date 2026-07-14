# -*- coding: utf-8 -*-
"""
LIMITES POR SESION (v2) — el cambio que pidio Alex.

En v1 el limite era POR DIA (60 emails/dia acumulados). En v2 el limite es POR
SESION: cada vez que Alex abre el bot y lanza una ronda, esa ronda puede enviar
hasta SESION_EMAILS y SESION_WHATSAPP. Al terminar, puede lanzar otra ronda
cuando quiera, las veces que quiera.

El contador diario SIGUE EXISTIENDO pero solo como TELEMETRIA y aviso honesto:
si el total del dia supera el umbral de riesgo, se le avisa UNA vez por sesion
(es su cuenta y su decision; el sistema informa, no bloquea).
"""
import datetime as _dt

from base import leer_json, escribir_json, DATA, log

SESION_EMAILS = 60        # tope de emails POR RONDA/SESION
SESION_WHATSAPP = 10      # tope de WhatsApp POR RONDA/SESION
UMBRAL_AVISO_DIA = 80     # si el dia acumula mas que esto, aviso de riesgo (no bloqueo)

ENVIADOS = DATA / "enviados_email.json"
WA_ENVIADOS = DATA / "whatsapp_enviados.json"


def enviados_hoy():
    hoy = _dt.date.today().isoformat()
    env = leer_json(ENVIADOS, {})
    em = sum(1 for v in env.values() if isinstance(v, dict) and v.get("fecha") == hoy)
    wa = leer_json(WA_ENVIADOS, {})
    wh = sum(1 for v in wa.values() if v == hoy)
    return em, wh


def cupo_sesion():
    """Cupos de ESTA sesion. Siempre el maximo por sesion (no resta lo del dia)."""
    return SESION_EMAILS, SESION_WHATSAPP


def aviso_riesgo_si_toca(tg=None):
    """Si el acumulado del dia supera el umbral, avisa UNA vez (sin bloquear)."""
    em, _ = enviados_hoy()
    if em >= UMBRAL_AVISO_DIA and tg is not None:
        tg.enviar_texto(
            f"⚠️ Llevas {em} emails hoy desde Gmail. Por encima de ~{UMBRAL_AVISO_DIA} "
            f"sube el riesgo de spam con cuenta gratuita. El sistema no te frena — "
            f"solo te aviso. (Solución definitiva: dominio de envío propio, "
            f"ENTREGABILIDAD_LEEME.md.)")
        return True
    return False


def registrar_email(dest, datos):
    env = leer_json(ENVIADOS, {})
    env[dest] = datos
    escribir_json(ENVIADOS, env)


def registrar_whatsapp(lead_id):
    hoy = _dt.date.today().isoformat()
    wa = leer_json(WA_ENVIADOS, {})
    wa[lead_id] = hoy
    escribir_json(WA_ENVIADOS, wa)
