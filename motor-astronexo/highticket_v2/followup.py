# -*- coding: utf-8 -*-
"""
SECUENCIA DE SEGUIMIENTO (follow-ups) — la mejora de mayor impacto.

Dato real: el 80% de las respuestas en outreach frio vienen del 2º-4º toque. Un
solo email = 1-3% de respuesta; 3-4 toques bien hechos = 8-12%. Por eso "500
correos, 0 respuestas": era 1 toque y a esperar.

Este modulo, para cada lead en estado 'enviado' que NO respondio y lleva >= N dias
sin tocar, genera un follow-up CORTO con un angulo distinto (no repetir el 1er
email) y lo prepara para enviar (respetando el tope diario y el warm-up).

Cadencia: toque 2 al dia +3, toque 3 al dia +7. Se DETIENE si el lead responde
(pasa a 'respondio'/'propuesta_lista') o si se descarta.

Los follow-ups se mandan por el MISMO canal email, reusando enviar_email_inmediato
del autopilot via callback, o se proponen en una tanda aparte por Telegram.
"""
import datetime as _dt
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_PADRE = str(AQUI.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

import config
from core_io import escribir_json, leer_json
from core_log import log

try:
    import ia2 as ia
except Exception:
    ia = None

from base import PIPELINE, ENVIADOS as _ENV_BASE
SENDER = config.SENDER

# dias desde el ultimo toque para disparar cada follow-up
CADENCIA = {1: 3, 2: 7}   # toque 2 a los 3 dias del 1; toque 3 a los 7 del 1

SYSTEM = (
    "Eres un vendedor B2B que escribe follow-ups en frio MUY breves y humanos. "
    "Un follow-up NO repite el primer email: aporta un angulo nuevo o un recordatorio "
    "amable de 2 lineas. Prohibido sonar a plantilla, prohibido reproches ('no me has "
    "contestado'), prohibido links. Maximo 35 palabras. CTA = una pregunta facil."
)


def _dias_desde(fecha_str):
    try:
        f = _dt.datetime.strptime(fecha_str[:10], "%Y-%m-%d").date()
        return (_dt.date.today() - f).days
    except Exception:
        return 999


def _generar_followup(lead, num_toque):
    """Texto corto de follow-up. num_toque = 2 o 3."""
    nombre = lead.get("nombre", "")
    aud = lead.get("ht_audit", {})
    idioma = lead.get("ht_msg", {}).get("idioma", "espanol")
    angulos = {
        2: "Recuerda con una frase el problema concreto y pregunta si es buen momento.",
        3: ("Ultimo toque suave: ofrece mandar un ejemplo de 1 minuto sin compromiso "
            "y deja la puerta abierta sin presionar."),
    }
    if ia is not None:
        prompt = (
            f"Negocio: {nombre} ({lead.get('nicho','')}).\n"
            f"Problema observado en su web: {aud.get('evidencia','')[:120]}.\n"
            f"Es el toque numero {num_toque} (ya le escribi una vez, no respondio).\n"
            f"{angulos.get(num_toque,'')}\n"
            f"Escribe SOLO el cuerpo del email en {idioma}, maximo 35 palabras, "
            f"sin asunto, sin firma, sin links."
        )
        try:
            out = ia.generar(prompt, system=SYSTEM, temperature=0.7)
            if out and len(out) < 400 and "[" not in out:
                cuerpo = out.strip().strip('"')
                return _con_firma(cuerpo)
        except Exception as e:
            log.warning("IA follow-up fallo: %s", e)
    # plantilla de respaldo
    if num_toque == 2:
        cuerpo = (f"Hola, te escribí hace unos días sobre {nombre}. "
                  f"¿Es buen momento para enseñarte la idea, o lo dejamos para más adelante?")
    else:
        cuerpo = (f"Sin presión: si te viene bien, te mando un ejemplo de 1 minuto "
                  f"aplicado a {nombre}. Si no es el momento, lo entiendo perfectamente.")
    return _con_firma(cuerpo)


def _con_firma(cuerpo):
    return f"{cuerpo}\n\n{SENDER['nombre']} — {SENDER['marca']}"


def _asunto_followup(lead, num_toque):
    nombre = lead.get("nombre", "")
    return f"Re: {nombre}" if num_toque == 2 else f"{nombre} (última)"


def preparar_followups():
    """Marca los leads que TOCA seguir hoy y les pone ht_followup pendiente.
    Devuelve la lista de leads listos para reenviar (estado 'followup_listo')."""
    pipeline = leer_json(PIPELINE, [])
    enviados_log = leer_json(_ENV_BASE, {})
    listos = []
    for l in pipeline:
        if l.get("ht_estado") != "enviado":
            continue              # solo se sigue a quien se envio y no respondio
        if not l.get("email"):
            continue
        reg = enviados_log.get((l.get("email") or "").lower())
        fecha1 = (reg or {}).get("fecha") or l.get("ht_creado", "")
        toques = l.get("ht_toques", 1)   # ya hubo 1 (el envio inicial)
        if toques >= 3:
            continue              # maximo 3 toques
        prox = toques               # toque 2 si toques==1, etc.
        dias_necesarios = CADENCIA.get(prox)
        if dias_necesarios is None:
            continue
        if _dias_desde(fecha1) < dias_necesarios:
            continue              # aun no toca
        if l.get("ht_followup_pendiente"):
            continue              # ya preparado, esperando envio
        num_toque = toques + 1
        l["ht_followup"] = {
            "asunto": _asunto_followup(l, num_toque),
            "cuerpo": _generar_followup(l, num_toque),
            "num_toque": num_toque,
        }
        l["ht_followup_pendiente"] = True
        listos.append(l)
        log.info("Follow-up #%d preparado para %s", num_toque, l.get("nombre"))
    escribir_json(PIPELINE, pipeline)
    return pipeline, listos


if __name__ == "__main__":
    pipeline, listos = preparar_followups()
    print(f"Follow-ups preparados: {len(listos)}")
    for l in listos[:5]:
        f = l.get("ht_followup", {})
        print(f"\n{l.get('nombre')} (toque {f.get('num_toque')})")
        print(f"  ASUNTO: {f.get('asunto')}")
        print(f"  {f.get('cuerpo')}")
