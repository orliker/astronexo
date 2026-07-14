# -*- coding: utf-8 -*-
"""
E/S de JSON segura y ATOMICA para el Motor AstroNexo.

Problema que resuelve: el codigo antiguo hacia `ruta.write_text(json.dumps(...))`
en cada operacion. Si el proceso moria a mitad de escritura, el fichero quedaba
truncado y se perdia TODA la campana / el historial. Aqui escribimos a un .tmp
y hacemos os.replace (atomico en el mismo volumen): o se escribe entero, o no
se toca el original.
"""
import json
import os
from pathlib import Path

from core_log import log


def leer_json(ruta, por_defecto=None):
    """Lee JSON de forma segura. Si no existe o esta corrupto, devuelve por_defecto."""
    ruta = Path(ruta)
    if not ruta.exists():
        return por_defecto
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        log.warning("JSON corrupto o ilegible en %s (%s). Uso valor por defecto.", ruta.name, e)
        return por_defecto


def escribir_json(ruta, data, indent=2):
    """Escribe JSON de forma ATOMICA: .tmp + os.replace. Nunca deja el fichero a medias."""
    ruta = Path(ruta)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=indent), encoding="utf-8")
        os.replace(tmp, ruta)  # atomico en el mismo volumen
    except OSError as e:
        log.error("No pude escribir %s: %s", ruta.name, e)
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise
