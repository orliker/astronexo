# -*- coding: utf-8 -*-
"""
IA con reintentos + CORTOCIRCUITO (anti rate-limit de los tiers gratis).

Dos modos de fallo distintos, dos respuestas distintas:
  - Fallo PASAJERO (pico de tokens/minuto): reintenta con espera corta (4s, 10s).
  - CUOTA DIARIA AGOTADA (tokens/dia): no tiene arreglo con esperas. Tras 2
    fallos totales consecutivos se abre el cortocircuito: el resto de la tanda
    usa las plantillas de respaldo SIN perder minutos reintentando. El propio
    proceso lo reintenta de nuevo pasados 10 minutos (por si la ventana
    deslizante ya libero cupo).

Capacidad real del tier gratis de Groq: ~100K tokens/dia ≈ 35-40 leads/dia con
perfil + mensajes completos. Suficiente para el volumen diario objetivo.
"""
import sys
import time
from pathlib import Path

_PADRE = str(Path(__file__).resolve().parent.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

try:
    from core_log import log
except Exception:  # pragma: no cover
    import logging
    log = logging.getLogger("ia_robusta")

try:
    import ia as _ia
except Exception:
    _ia = None

_ESPERAS = (4, 10)          # reintentos cortos (fallo pasajero)
_FALLOS_PARA_ABRIR = 2      # fallos totales seguidos -> cortocircuito
_REARME_SEGUNDOS = 600      # tras 10 min se vuelve a intentar

_fallos_seguidos = 0
_abierto_hasta = 0.0


def disponible():
    return _ia is not None


def _circuito_abierto():
    return time.time() < _abierto_hasta


def _registrar(exito):
    global _fallos_seguidos, _abierto_hasta
    if exito:
        _fallos_seguidos = 0
        return
    _fallos_seguidos += 1
    if _fallos_seguidos >= _FALLOS_PARA_ABRIR:
        _abierto_hasta = time.time() + _REARME_SEGUNDOS
        log.warning("IA: cuota probablemente agotada. Plantillas de respaldo "
                    "durante %d min (la calidad baja, el flujo NO se para).",
                    _REARME_SEGUNDOS // 60)


def _intentar(fn):
    """Ejecuta fn con reintentos cortos. Devuelve resultado o None."""
    if _ia is None or _circuito_abierto():
        return None
    for i, espera in enumerate((0,) + _ESPERAS):
        if espera:
            time.sleep(espera)
        try:
            out = fn()
        except Exception as e:
            log.warning("IA excepcion: %s", e)
            out = None
        if out:
            _registrar(True)
            return out
    _registrar(False)
    return None


def generar(prompt, system="", temperature=0.7):
    return _intentar(lambda: _ia.generar(prompt, system=system, temperature=temperature))


def generar_json(prompt, system="", temperature=0.3):
    out = _intentar(lambda: _ia.generar_json(prompt, system=system, temperature=temperature))
    return out if isinstance(out, dict) else None
