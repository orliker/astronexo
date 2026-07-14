import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from health_check import inspect_batch, minimum_required
from campaign_store import CampaignStore


def good_lead(index=0, phone=None):
    return {
        "nombre": f"Lead {index}",
        "telefono": phone or str(34610000000 + index),
        "country": "ES",
        "nicho": "clinica_medica",
        "contact_confidence": 0.9,
        "lead_quality_score": 82,
        "commercial_priority_score": 82,
        "probability_score": 90,
        "web_status": "good",
        "web_confidence": 0.9,
        "evidence": [f"web_oficial:https://lead{index}.example"],
        "service_key": "whatsapp_agenda",
        "service_label": "automatizacion de WhatsApp para responder, filtrar y agendar",
        "commercial_pain": "consultas repetidas, citas sin cerrar y tiempo perdido respondiendo a mano",
        "closing_grade": "A",
        "closing_score": 86,
        "closing_sendable": True,
        "closing_reasons": ["perfil_cierre_coherente"],
        "mensaje": (
            f"Hola. Estuve conociendo Lead {index} y pense una idea "
            "para cerrar citas por WhatsApp sin hacerlo todo a mano. ¿Te la enseño?"
        ),
        "quality_errors": [],
    }


class HealthCheckTests(unittest.TestCase):
    def test_explicit_weekend_partial_uses_its_verified_minimum(self):
        self.assertEqual(
            minimum_required(
                {
                    "date": "2026-06-27",
                    "minimum": 2,
                    "weekend_partial": True,
                }
            ),
            2,
        )

    def test_normal_batch_keeps_daily_floor(self):
        self.assertEqual(
            minimum_required(
                {
                    "date": "2026-06-27",
                    "minimum": 2,
                    "weekend_partial": False,
                }
            ),
            15,
        )

    def test_duplicate_phone_blocks_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.json"
            path.write_text(
                json.dumps(
                    {
                        "date": date.today().isoformat(),
                        "status": "approved",
                        "objective": 20,
                        "minimum": 15,
                        "leads": [
                            {**good_lead(1, "34611111111"), "nombre": "A"},
                            {**good_lead(2, "34611111111"), "nombre": "B"},
                        ],
                    }
                ),
                encoding="utf-8",
            )

            report = inspect_batch(path)

        self.assertFalse(report["ok"])
        self.assertIn("duplicate_phone", report["errors"])

    def test_valid_pool_with_minimum_candidates_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.json"
            db_path = Path(directory) / "campaigns.db"
            store = CampaignStore(db_path)
            campaign_id = store.create_campaign(date.today().isoformat())
            leads = [good_lead(index) for index in range(20)]
            for lead in leads:
                store.upsert_candidate(campaign_id, lead)
            store.close()
            path.write_text(
                json.dumps(
                    {
                        "date": date.today().isoformat(),
                        "status": "approved",
                        "objective": 20,
                        "minimum": 15,
                        "campaign_id": campaign_id,
                        "leads": leads,
                    }
                ),
                encoding="utf-8",
            )

            report = inspect_batch(path, db_path=db_path)

        self.assertTrue(report["ok"])
        self.assertEqual(report["sendable"], 20)

    def test_missing_campaign_id_blocks_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.json"
            path.write_text(
                json.dumps(
                    {
                        "date": date.today().isoformat(),
                        "status": "approved",
                        "objective": 20,
                        "minimum": 15,
                        "leads": [],
                    }
                ),
                encoding="utf-8",
            )

            report = inspect_batch(path, db_path=Path(directory) / "campaigns.db")

        self.assertFalse(report["ok"])
        self.assertIn("missing_campaign_id", report["errors"])

    def test_candidates_outside_current_batch_do_not_make_target_reachable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.json"
            db_path = Path(directory) / "campaigns.db"
            store = CampaignStore(db_path)
            campaign_id = store.create_campaign(date.today().isoformat())
            leads = [good_lead(index) for index in range(20)]
            for lead in leads:
                store.upsert_candidate(campaign_id, lead)
            store.close()
            path.write_text(
                json.dumps(
                    {
                        "date": date.today().isoformat(),
                        "status": "approved",
                        "objective": 20,
                        "minimum": 15,
                        "campaign_id": campaign_id,
                        "leads": leads[:1],
                    }
                ),
                encoding="utf-8",
            )

            report = inspect_batch(path, db_path=db_path)

        self.assertEqual(report["campaign_sendable"], 1)
        self.assertIn("target_not_reachable", report["errors"])

    def test_missing_closing_metadata_blocks_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.json"
            db_path = Path(directory) / "campaigns.db"
            store = CampaignStore(db_path)
            campaign_id = store.create_campaign(date.today().isoformat())
            lead = good_lead(1)
            lead.pop("service_key")
            lead.pop("closing_grade")
            store.upsert_candidate(campaign_id, lead)
            store.close()
            path.write_text(
                json.dumps(
                    {
                        "date": date.today().isoformat(),
                        "status": "approved",
                        "objective": 20,
                        "minimum": 15,
                        "campaign_id": campaign_id,
                        "leads": [lead],
                    }
                ),
                encoding="utf-8",
            )

            report = inspect_batch(path, db_path=db_path)

        self.assertFalse(report["ok"])
        self.assertIn("missing_closing_metadata", report["details"][0]["errors"])

    def test_chain_lead_blocks_batch_even_with_valid_message(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.json"
            db_path = Path(directory) / "campaigns.db"
            store = CampaignStore(db_path)
            campaign_id = store.create_campaign(date.today().isoformat())
            lead = {
                **good_lead(1),
                "nombre": "Worten Cascais",
                "web_url_verified": "https://www.worten.pt",
            }
            store.upsert_candidate(campaign_id, lead)
            store.close()
            path.write_text(
                json.dumps(
                    {
                        "date": date.today().isoformat(),
                        "status": "approved",
                        "objective": 20,
                        "minimum": 15,
                        "campaign_id": campaign_id,
                        "leads": [lead],
                    }
                ),
                encoding="utf-8",
            )

            report = inspect_batch(path, db_path=db_path)

        self.assertFalse(report["ok"])
        self.assertIn("marca_o_cadena_poco_apta", report["details"][0]["errors"])


if __name__ == "__main__":
    unittest.main()
