import importlib.util
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from business_availability import availability_for, enrich_availability
from local_paths import MOTOR

SCRAPER_ROOT = MOTOR
if str(SCRAPER_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRAPER_ROOT))

import core_validacion as scraper_core_validacion


def load_scraper_search_module():
    spec = importlib.util.spec_from_file_location(
        "task1_buscar_leads_module",
        SCRAPER_ROOT / "1_buscar_leads.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BusinessAvailabilityTests(unittest.TestCase):
    def test_24_7_is_open_all_day(self):
        result = availability_for("24/7", datetime(2026, 6, 27, 3, 15))

        self.assertEqual(result.status, "open")
        self.assertEqual(result.day_code, "Sa")
        self.assertEqual(result.intervals, [("00:00", "24:00")])

    def test_mo_sa_opens_saturday_but_not_sunday(self):
        saturday = availability_for("Mo-Sa 09:00-18:00", datetime(2026, 6, 27, 11, 0))
        sunday = availability_for("Mo-Sa 09:00-18:00", datetime(2026, 6, 28, 11, 0))

        self.assertEqual(saturday.status, "open")
        self.assertEqual(sunday.status, "closed")
        self.assertEqual(sunday.reason, "day_off")

    def test_split_shift_returns_closed_between_intervals(self):
        result = availability_for(
            "Mo-Fr 09:00-13:00,15:00-19:00",
            datetime(2026, 6, 22, 14, 0),
        )

        self.assertEqual(result.status, "closed")
        self.assertEqual(
            result.intervals,
            [("09:00", "13:00"), ("15:00", "19:00")],
        )

    def test_overnight_shift_spills_into_next_day(self):
        result = availability_for("Fr 22:00-02:00", datetime(2026, 6, 27, 1, 0))

        self.assertEqual(result.status, "open")
        self.assertEqual(result.day_code, "Sa")
        self.assertEqual(result.intervals, [("00:00", "02:00")])

    def test_sa_off_is_closed(self):
        result = availability_for(
            "Mo-Fr 09:00-18:00; Sa off; Su 10:00-14:00",
            datetime(2026, 6, 27, 12, 0),
        )

        self.assertEqual(result.status, "closed")
        self.assertEqual(result.reason, "day_off")
        self.assertEqual(result.intervals, [])

    def test_su_off_is_closed(self):
        result = availability_for(
            "Mo-Sa 09:00-18:00; Su off",
            datetime(2026, 6, 28, 12, 0),
        )

        self.assertEqual(result.status, "closed")
        self.assertEqual(result.reason, "day_off")

    def test_empty_schedule_is_unknown(self):
        result = availability_for("", datetime(2026, 6, 27, 12, 0))

        self.assertEqual(result.status, "unknown")
        self.assertEqual(result.reason, "empty_hours")

    def test_unsupported_schedule_is_unknown_never_open(self):
        result = availability_for(
            "Mo-Fr sunrise-sunset",
            datetime(2026, 6, 23, 12, 0),
        )

        self.assertEqual(result.status, "unknown")
        self.assertEqual(result.reason, "unsupported_syntax")
        self.assertEqual(result.intervals, [])

    def test_enrich_availability_preserves_metadata(self):
        checked_at = datetime(2026, 6, 27, 11, 0)
        lead = {
            "nombre": "Clinica Norte",
            "horario": "Mo-Sa 09:00-18:00",
            "opening_hours_raw": "Mo-Sa 09:00-18:00",
            "hours_source": "osm_opening_hours",
        }

        enriched = enrich_availability(lead, checked_at)

        self.assertEqual(enriched["opening_hours_raw"], "Mo-Sa 09:00-18:00")
        self.assertEqual(enriched["hours_source"], "osm_opening_hours")
        self.assertEqual(enriched["hours_checked_at"], checked_at.isoformat())
        self.assertTrue(enriched["opens_saturday"])
        self.assertFalse(enriched["opens_sunday"])
        self.assertEqual(enriched["availability"]["status"], "open")

    def test_core_validacion_adapter_marks_unknown_weekend_as_none(self):
        checked_at = datetime(2026, 6, 27, 11, 0)

        metadata = scraper_core_validacion.availability_metadata(
            "Mo-Fr sunrise-sunset",
            checked_at=checked_at,
            source="osm_opening_hours",
        )

        self.assertEqual(metadata["opening_hours_raw"], "Mo-Fr sunrise-sunset")
        self.assertEqual(metadata["hours_source"], "osm_opening_hours")
        self.assertEqual(metadata["hours_checked_at"], checked_at.isoformat())
        self.assertIsNone(metadata["opens_saturday"])
        self.assertIsNone(metadata["opens_sunday"])

    def test_core_validacion_adapter_detects_weekend_opening_locally(self):
        metadata = scraper_core_validacion.availability_metadata(
            "Mo-Sa 09:00-18:00",
            checked_at=datetime(2026, 6, 27, 11, 0),
            source="osm_opening_hours",
        )

        self.assertTrue(metadata["opens_saturday"])
        self.assertFalse(metadata["opens_sunday"])

    def test_core_validacion_adapter_can_timestamp_without_injected_clock(self):
        metadata = scraper_core_validacion.availability_metadata(
            "Mo-Sa 09:00-18:00",
            source="osm_opening_hours",
        )

        self.assertTrue(metadata["opens_saturday"])
        datetime.fromisoformat(metadata["hours_checked_at"])

    def test_osm_extractor_propagates_availability_metadata(self):
        search_module = load_scraper_search_module()

        lead = search_module.extraer(
            {
                "type": "node",
                "id": 1,
                "tags": {
                    "amenity": "clinic",
                    "name": "Clinica Norte",
                    "opening_hours": "Mo-Sa 09:00-18:00",
                    "phone": "+34 611 111 111",
                },
                "lat": 40.0,
                "lon": -3.0,
            },
            "Madrid, Espana",
        )

        self.assertEqual(lead["opening_hours_raw"], "Mo-Sa 09:00-18:00")
        self.assertEqual(lead["hours_source"], "osm_opening_hours")
        self.assertTrue(lead["opens_saturday"])
        self.assertFalse(lead["opens_sunday"])
        self.assertEqual(
            datetime.fromisoformat(lead["hours_checked_at"]).isoformat(),
            lead["hours_checked_at"],
        )

    def test_duckduckgo_branch_adds_explicit_unknown_metadata(self):
        search_module = load_scraper_search_module()

        class FakeDDGS:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def text(self, _query, max_results=10):
                return [
                    {
                        "title": "Clinica Norte - contacto",
                        "body": "clinica dental contacto contacto@ejemplo.com",
                        "href": "https://instagram.com/clinicanorte",
                    }
                ]

        with (
            patch.object(search_module, "HAS_DDG", True),
            patch.object(search_module, "DDGS", FakeDDGS, create=True),
            patch.object(search_module, "pausa_humana", lambda **_kwargs: None),
        ):
            leads = search_module.buscar_en_duckduckgo("Madrid, Espana")

        self.assertEqual(len(leads), 1)
        lead = leads[0]
        self.assertEqual(lead["opening_hours_raw"], "")
        self.assertEqual(lead["hours_source"], "duckduckgo_search")
        self.assertEqual(
            datetime.fromisoformat(lead["hours_checked_at"]).isoformat(),
            lead["hours_checked_at"],
        )
        self.assertIsNone(lead["opens_saturday"])
        self.assertIsNone(lead["opens_sunday"])


if __name__ == "__main__":
    unittest.main()
