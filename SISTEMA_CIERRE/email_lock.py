# -*- coding: utf-8 -*-
"""Atomic owner-aware lock for the direct email sender."""

import json
import os
import time
import uuid
from pathlib import Path

from wa_lock import _pid_alive


LOCK = Path(__file__).resolve().parent / "email.lock"
MAX_AGE = 10800
_OWNED_TOKEN = None


def _read_lock():
    try:
        return json.loads(LOCK.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _is_stale(data):
    age = time.time() - float(data.get("ts", 0) or 0)
    return age >= MAX_AGE or not _pid_alive(data.get("pid"))


def acquire(owner):
    global _OWNED_TOKEN
    for _ in range(2):
        token = uuid.uuid4().hex
        try:
            fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if not _is_stale(_read_lock()):
                return False
            try:
                LOCK.unlink()
            except OSError:
                return False
            continue
        try:
            os.write(
                fd,
                json.dumps(
                    {
                        "owner": owner,
                        "pid": os.getpid(),
                        "ts": time.time(),
                        "token": token,
                    }
                ).encode("utf-8"),
            )
        finally:
            os.close(fd)
        _OWNED_TOKEN = token
        return True
    return False


def release():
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
        pass
    _OWNED_TOKEN = None
    return True
