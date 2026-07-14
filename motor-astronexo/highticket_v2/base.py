# -*- coding: utf-8 -*-
"""
BASE DE LA V2 — rutas de datos compartidos, lock de archivos y cache persistente.

DATOS COMPARTIDOS: la v2 lee y escribe los MISMOS archivos de estado que la v1
(pipeline.json, enviados_email.json, whatsapp_enviados.json, propuestas/). Asi
no se pierde historial ni deduplicacion al cambiar de version.

LOCK: toda escritura del pipeline pasa por candado de fichero (lockfile O_EXCL
con reintentos). Dos procesos ya no se pisan (la race condition que en v1 nos
hizo perder estados varias veces).

CACHE PERSISTENTE (cache.json): por dominio/lead se guardan resultados caros:
  - auditoria web (señales) con TTL 7 dias
  - perfil del investigador con TTL 30 dias
  - verificacion de buzon con TTL 30 dias
  - DESCARTES por lead-id (con motivo): las rondas siguientes los saltan al
    instante en vez de re-auditar los mismos muertos una y otra vez.
"""
import json
import os
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MOTOR = AQUI.parent
DATA = MOTOR / "highticket"          # los datos viven en la v1 (compartidos)
sys.path.insert(0, str(MOTOR))

from core_io import escribir_json, leer_json   # E/S atomica del motor
from core_log import log

PIPELINE = DATA / "pipeline.json"
ENVIADOS = DATA / "enviados_email.json"
WA_ENVIADOS = DATA / "whatsapp_enviados.json"
PROPUESTAS_DIR = DATA / "propuestas"
CACHE_FILE = DATA / "cache_v2.json"
LOCK_FILE = DATA / "pipeline.lock"


# ---------------------------------------------------------------------------
# LOCK de fichero (Windows-safe): O_CREAT|O_EXCL como candado, con reintentos.
# ---------------------------------------------------------------------------
class LockPipeline:
    """with LockPipeline(): ...  — serializa el acceso al pipeline entre procesos."""

    def __init__(self, timeout=20):
        self.timeout = timeout
        self.fd = None

    def __enter__(self):
        inicio = time.time()
        while True:
            try:
                self.fd = os.open(str(LOCK_FILE), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(self.fd, str(os.getpid()).encode())
                return self
            except FileExistsError:
                # candado huerfano de un proceso muerto: si tiene >120s, romperlo
                try:
                    if time.time() - LOCK_FILE.stat().st_mtime > 120:
                        LOCK_FILE.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                if time.time() - inicio > self.timeout:
                    log.warning("Lock del pipeline ocupado >%ds; sigo sin lock "
                                "(mejor que bloquearse).", self.timeout)
                    return self
                time.sleep(0.25)

    def __exit__(self, *a):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            try:
                LOCK_FILE.unlink(missing_ok=True)
            except OSError:
                pass
        return False


def leer_pipeline():
    return leer_json(PIPELINE, [])


def guardar_pipeline(pipeline):
    with LockPipeline():
        escribir_json(PIPELINE, pipeline)


def actualizar_lead(lead_id, **campos):
    """Re-lee, actualiza SOLO ese lead y guarda, todo bajo lock. La forma segura
    de tocar un lead desde cualquier proceso sin pisar a otros."""
    with LockPipeline():
        pipeline = leer_json(PIPELINE, [])
        for l in pipeline:
            if l.get("id") == lead_id:
                l.update(campos)
                break
        escribir_json(PIPELINE, pipeline)


# ---------------------------------------------------------------------------
# CACHE persistente con TTL.
# ---------------------------------------------------------------------------
_TTL = {"web": 7 * 86400, "perfil": 30 * 86400, "buzon": 30 * 86400,
        "descarte": 30 * 86400}


def _cache_leer():
    return leer_json(CACHE_FILE, {"web": {}, "perfil": {}, "buzon": {}, "descarte": {}})


_cache_mem = None


def cache_get(tipo, clave):
    global _cache_mem
    if _cache_mem is None:
        _cache_mem = _cache_leer()
    ent = _cache_mem.get(tipo, {}).get(clave)
    if not ent:
        return None
    if time.time() - ent.get("ts", 0) > _TTL.get(tipo, 86400):
        return None
    return ent.get("v")


def cache_put(tipo, clave, valor):
    global _cache_mem
    if _cache_mem is None:
        _cache_mem = _cache_leer()
    _cache_mem.setdefault(tipo, {})[clave] = {"ts": time.time(), "v": valor}


def cache_flush():
    """Persistir la cache a disco (llamar al final de la ronda, no en cada put)."""
    if _cache_mem is not None:
        escribir_json(CACHE_FILE, _cache_mem)
