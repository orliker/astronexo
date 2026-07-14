import os
from datetime import date, timedelta
from unittest.mock import patch

import wa_rampa


def _sin_override():
    env = dict(os.environ)
    env.pop("ASTRONEXO_WA_DIA", None)
    return env


def test_rampa_semana_1_es_8():
    with patch.dict(os.environ, _sin_override(), clear=True):
        assert wa_rampa.tope_diario(wa_rampa.FECHA_DESBLOQUEO) == 8
        assert wa_rampa.tope_diario(wa_rampa.FECHA_DESBLOQUEO + timedelta(days=6)) == 8


def test_rampa_semana_2_es_15():
    with patch.dict(os.environ, _sin_override(), clear=True):
        assert wa_rampa.tope_diario(wa_rampa.FECHA_DESBLOQUEO + timedelta(days=7)) == 15
        assert wa_rampa.tope_diario(wa_rampa.FECHA_DESBLOQUEO + timedelta(days=13)) == 15


def test_rampa_estable_es_20():
    with patch.dict(os.environ, _sin_override(), clear=True):
        assert wa_rampa.tope_diario(wa_rampa.FECHA_DESBLOQUEO + timedelta(days=14)) == 20
        assert wa_rampa.tope_diario(wa_rampa.FECHA_DESBLOQUEO + timedelta(days=90)) == 20


def test_env_solo_puede_frenar_la_rampa():
    with patch.dict(os.environ, {"ASTRONEXO_WA_DIA": "5"}):
        assert wa_rampa.tope_diario(date(2026, 12, 1)) == 5
    # Un valor viejo alto en un .bat nunca supera la rampa vigente.
    with patch.dict(os.environ, {"ASTRONEXO_WA_DIA": "99"}):
        assert wa_rampa.tope_diario(wa_rampa.FECHA_DESBLOQUEO) == 8
