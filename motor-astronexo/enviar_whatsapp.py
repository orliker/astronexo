# -*- coding: utf-8 -*-
"""
Envio de WhatsApp HUMANIZADO (antibloqueo).

ADVERTENCIA HONESTA: automatizar WhatsApp para mensajes en frio va contra sus
terminos y NINGUNA tecnica lo hace 100% seguro. Esto REDUCE el riesgo al maximo
razonable, pero el numero todavia puede ser limitado/baneado. Usa un numero que
no te importe perder y respeta los limites.

Medidas: limite diario propio, solo horario comercial, pausas largas gaussianas,
validacion de numero, y kill-switch si hay fallos seguidos (probable challenge).
Se elimina el `pyautogui.press('enter')` a ciegas y el `Ctrl+W` ciego: ahora
pywhatkit cierra su propia pestana de forma controlada.
"""
import datetime as _dt
from pathlib import Path

from core_log import log
from core_throttle import en_horario_comercial

AQUI = Path(__file__).parent


def _validar_numero(telefono):
    """Normaliza a formato internacional con +. Devuelve None si no es valido."""
    if not telefono:
        return None
    t = str(telefono).strip()
    if not t.startswith("+"):
        t = "+" + t
    digitos = "".join(c for c in t if c.isdigit())
    if len(digitos) < 8 or len(digitos) > 15:  # rango E.164 razonable
        return None
    return t


def enviar_whatsapp_auto(telefono, mensaje, respetar_horario=True):
    """Envia UN WhatsApp via pywhatkit, de forma controlada.

    Devuelve True si se proceso el envio, False si fallo o se rechazo.
    NO mete pausas entre envios: de eso se encarga el orquestador (3_enviar_automatico).
    """
    numero = _validar_numero(telefono)
    if not numero:
        log.warning("[WhatsApp] Numero invalido: %r. Salto.", telefono)
        return False
    if not mensaje or not mensaje.strip():
        log.warning("[WhatsApp] Mensaje vacio para %s. Salto.", numero)
        return False
    if respetar_horario and not en_horario_comercial():
        log.info("[WhatsApp] Fuera de horario comercial. No envio a %s ahora.", numero)
        return False

    try:
        import pywhatkit
    except ImportError:
        log.error("[WhatsApp] pywhatkit no instalado. pip install pywhatkit")
        return False

    try:
        log.info("[WhatsApp] Enviando a %s...", numero)
        # tab_close=True + close_time: pywhatkit cierra SU pestana de forma
        # controlada (sin Ctrl+W ciego que podia cerrarte otra ventana).
        # wait_time amplio para que WhatsApp Web cargue antes de escribir.
        pywhatkit.sendwhatmsg_instantly(
            numero, mensaje,
            wait_time=25,
            tab_close=True,
            close_time=5,
        )
        log.info("[WhatsApp] Enviado a %s.", numero)
        return True
    except Exception as e:
        log.warning("[WhatsApp] Error enviando a %s: %s", numero, e)
        return False


if __name__ == "__main__":
    log.info("Modulo de WhatsApp humanizado listo. Se usa desde 3_enviar_automatico.py.")
