# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import verificar_whatsapp as wv


class WhatsAppCacheTests(unittest.TestCase):
    def _cache(self, tmp, data):
        Path(tmp, "whatsapp_numbers.json").write_text(
            json.dumps(data, ensure_ascii=False), encoding="utf-8"
        )

    def test_cache_hit_true_false_and_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            hoy = date.today().isoformat()
            self._cache(tmp, {
                "34611111111": {"has_wa": True, "checked_at": hoy},
                "34622222222": {"has_wa": False, "checked_at": hoy},
            })
            with patch.object(wv, "CACHE", Path(tmp, "whatsapp_numbers.json")):
                self.assertIs(wv.tiene_whatsapp_cache("34611111111"), True)
                self.assertIs(wv.tiene_whatsapp_cache("+34 622 222 222"), False)
                self.assertIsNone(wv.tiene_whatsapp_cache("34699999999"))  # no está

    def test_stale_entry_is_treated_as_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._cache(tmp, {"34611111111": {"has_wa": True, "checked_at": "2020-01-01"}})
            with patch.object(wv, "CACHE", Path(tmp, "whatsapp_numbers.json")):
                self.assertIsNone(wv.tiene_whatsapp_cache("34611111111"))  # caducado

    def test_filtrar_splits_by_cache_and_keeps_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            hoy = date.today().isoformat()
            self._cache(tmp, {
                "34611111111": {"has_wa": True, "checked_at": hoy},
                "34622222222": {"has_wa": False, "checked_at": hoy},
            })
            leads = [
                {"nombre": "Tiene", "telefono": "34611111111"},
                {"nombre": "NoTiene", "telefono": "34622222222"},
                {"nombre": "Desconocido", "telefono": "34633333333"},
            ]
            with patch.object(wv, "CACHE", Path(tmp, "whatsapp_numbers.json")):
                con, sin = wv.filtrar_con_whatsapp(leads)
            self.assertEqual({l["nombre"] for l in con}, {"Tiene", "Desconocido"})
            self.assertEqual([l["nombre"] for l in sin], ["NoTiene"])


if __name__ == "__main__":
    unittest.main()
