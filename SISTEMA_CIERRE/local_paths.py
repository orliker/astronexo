# -*- coding: utf-8 -*-
"""Local machine paths for the restored AstroNexo runtime."""

from __future__ import annotations

import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SISTEMA_CIERRE = ROOT / "SISTEMA_CIERRE"


def _path_from_env(name: str, fallback: Path) -> Path:
    value = os.environ.get(name, "").strip().strip('"')
    return Path(value) if value else fallback


MOTOR = _path_from_env("ASTRONEXO_MOTOR", ROOT / "motor-astronexo")
AURA_SERVER = _path_from_env("ASTRONEXO_AURA_SERVER", ROOT / "auramarketer" / "server")
