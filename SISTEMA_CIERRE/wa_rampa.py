# -*- coding: utf-8 -*-
"""Rampa de calentamiento del número de WhatsApp tras el desbloqueo (2026-07-12).

Investigado 2026: una cuenta recién desbloqueada está súper vigilada por el
anti-spam; subir el volumen de golpe la tumba en días. Rampa segura:
semana 1 -> 8/día; semana 2 -> 15/día; después 20/día si no hay avisos.

La variable de entorno ASTRONEXO_WA_DIA solo puede FRENAR la rampa (bajar el
tope si WhatsApp avisa); nunca la supera. Así un valor viejo alto olvidado en
un .bat no puede poner la cuenta en riesgo.
"""

from __future__ import annotations

import os
from datetime import date

FECHA_DESBLOQUEO = date(2026, 7, 12)
TOPE_SEMANA_1 = 8
TOPE_SEMANA_2 = 15
TOPE_ESTABLE = 20


def _tope_rampa(hoy: date) -> int:
    dias = max(0, (hoy - FECHA_DESBLOQUEO).days)
    if dias < 7:
        return TOPE_SEMANA_1
    if dias < 14:
        return TOPE_SEMANA_2
    return TOPE_ESTABLE


def tope_diario(hoy: date | None = None) -> int:
    rampa = _tope_rampa(hoy or date.today())
    override = os.environ.get("ASTRONEXO_WA_DIA", "").strip()
    if override:
        try:
            return max(1, min(int(override), rampa))
        except ValueError:
            pass
    return rampa
