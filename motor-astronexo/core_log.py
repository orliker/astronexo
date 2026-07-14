# -*- coding: utf-8 -*-
"""
Logging central del Motor AstroNexo.
Reemplaza los `print` de error y, sobre todo, los `except: pass` que tragaban
fallos en silencio. Un sistema autopiloto que oculta sus errores es indepurable.

Uso:
    from core_log import log
    log.info("arranque")
    log.warning("fallo no fatal en lead %s: %s", lead_id, err)

Escribe a consola (formato corto) y a motor.log (formato completo, rotativo).
"""
import logging
import sys
import os
import warnings
from logging.handlers import RotatingFileHandler
from pathlib import Path

AQUI = Path(__file__).parent
LOGFILE = AQUI / "motor.log"

_NIVEL = logging.INFO

# ---------------------------------------------------------------------------
# Silenciar el RUIDO cosmetico que ensucia la consola (no son errores reales):
#   - DeprecationWarning de lxml ('strip_cdata'), RuntimeWarning de duckduckgo,
#     ResourceWarning de urllib al limpiar HTTPError.
#   - Los logs INFO/WARNING internos de Scrapling/Playwright (cada web fetcheada).
# El usuario solo debe ver el progreso del motor, no las tripas de las librerias.
# ---------------------------------------------------------------------------
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)
warnings.filterwarnings("ignore", category=ResourceWarning)
os.environ.setdefault("PYTHONWARNINGS", "ignore")

for _ruidoso in ("scrapling", "playwright", "urllib3", "asyncio", "camoufox"):
    logging.getLogger(_ruidoso).setLevel(logging.ERROR)


def _construir():
    logger = logging.getLogger("astronexo")
    if logger.handlers:  # ya configurado (evita duplicar handlers al re-importar)
        return logger
    logger.setLevel(_NIVEL)
    logger.propagate = False

    # Consola: limpio, legible para el usuario.
    consola = logging.StreamHandler(sys.stdout)
    consola.setLevel(_NIVEL)
    consola.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(consola)

    # Fichero: con timestamp y nivel, rotación a 1MB x3 para no crecer sin freno.
    try:
        fich = RotatingFileHandler(LOGFILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        fich.setLevel(logging.DEBUG)
        fich.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s",
                                            datefmt="%Y-%m-%d %H:%M:%S"))
        logger.addHandler(fich)
    except Exception:
        # Si el fichero no se puede abrir (permisos), seguimos solo con consola.
        pass

    return logger


log = _construir()
