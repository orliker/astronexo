# -*- coding: utf-8 -*-
"""Candado atómico y con propietario para el perfil de WhatsApp Web."""

import json
import os
import time
import uuid
from pathlib import Path


LOCK = Path(__file__).resolve().parent / "wa.lock"
MAX_EDAD = 7200
_OWNED_TOKEN = None


def _pid_alive(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if os.name == "nt":
        try:
            import ctypes

            handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not handle:
                return False
            ctypes.windll.kernel32.CloseHandle(handle)
            return True
        except Exception:
            return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _read_lock():
    try:
        return json.loads(LOCK.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _lock_is_stale(data):
    age = time.time() - float(data.get("ts", 0) or 0)
    return age >= MAX_EDAD or not _pid_alive(data.get("pid"))


def adquirir(quien):
    """Adquiere el lock de forma atómica; solo un proceso puede ganarlo."""
    global _OWNED_TOKEN
    for _ in range(2):
        token = uuid.uuid4().hex
        try:
            fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if not _lock_is_stale(_read_lock()):
                return False
            try:
                LOCK.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                return False
            continue
        except OSError:
            return False
        try:
            payload = json.dumps(
                {
                    "quien": quien,
                    "pid": os.getpid(),
                    "ts": time.time(),
                    "token": token,
                }
            ).encode("utf-8")
            os.write(fd, payload)
        except Exception:
            try:
                LOCK.unlink()
            except OSError:
                pass
            return False
        finally:
            os.close(fd)
        _OWNED_TOKEN = token
        return True
    return False


def liberar():
    """Libera únicamente el lock adquirido por este proceso e instancia."""
    global _OWNED_TOKEN
    data = _read_lock()
    if (
        data.get("pid") != os.getpid()
        or not _OWNED_TOKEN
        or data.get("token") != _OWNED_TOKEN
    ):
        return False
    try:
        LOCK.unlink()
    except FileNotFoundError:
        _OWNED_TOKEN = None
        return True
    except OSError:
        return False
    _OWNED_TOKEN = None
    return True
