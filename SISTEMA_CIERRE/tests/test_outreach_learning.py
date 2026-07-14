import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from campaign_store import CampaignStore
from outreach_learning import apply_learning_adjustment, service_learning_adjustments


class OutreachLearningTests(unittest.TestCase):
    def test_service_adjustment_penalizes_repeated_wrong_contacts(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "campaigns.db"
            responses = Path(directory) / "auto_respondidos_wa.json"
            store = CampaignStore(db_path)
            phones = []
            try:
                campaign = store.create_campaign("2026-06-26", target=25, minimum=20)
                for index in range(5):
                    phone = f"3461111111{index}"
                    phones.append(phone)
                    candidate_id = store.upsert_candidate(
                        campaign,
                        {
                            "nombre": f"Clinica {index}",
                            "telefono": phone,
                            "nicho": "clinica_medica",
                            "service_key": "whatsapp_agenda",
                            "service_label": "automatizacion de WhatsApp",
                            "closing_grade": "A",
                            "closing_score": 84,
                        },
                    )
                    store.transition(candidate_id, "approved", "reserved")
                    store.transition(candidate_id, "reserved", "browser_opened")
                    store.transition(candidate_id, "browser_opened", "submitted")
                    store.transition(candidate_id, "submitted", "confirmed")
            finally:
                store.close()
            responses.write_text(
                json.dumps(
                    {
                        phone: {
                            "estado": "NO",
                            "response_reason": "contacto_equivocado",
                            "ultimo_cliente": "No somos esa empresa",
                        }
                        for phone in phones
                    }
                ),
                encoding="utf-8",
            )

            adjustments = service_learning_adjustments(db_path, responses, min_sent=5)

        self.assertLess(adjustments["whatsapp_agenda"], 0)

    def test_apply_learning_adjustment_keeps_traceable_learned_score(self):
        lead = {
            "service_key": "bot_prospeccion",
            "closing_score": 76,
            "closing_reasons": ["calidad_alta"],
        }

        adjusted = apply_learning_adjustment(lead, {"bot_prospeccion": 9})

        self.assertEqual(adjusted["learned_closing_score"], 85)
        self.assertIn("aprendizaje_servicio:+9", adjusted["closing_reasons"])
        self.assertNotIn("learned_closing_score", lead)

    def test_service_adjustment_ignores_stale_response_reasons(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "campaigns.db"
            responses = Path(directory) / "auto_respondidos_wa.json"
            store = CampaignStore(db_path)
            phones = []
            try:
                campaign = store.create_campaign("2026-06-26", target=25, minimum=20)
                for index in range(5):
                    phone = f"3462222222{index}"
                    phones.append(phone)
                    candidate_id = store.upsert_candidate(
                        campaign,
                        {
                            "nombre": f"Consultora {index}",
                            "telefono": phone,
                            "nicho": "consultora_negocio",
                            "service_key": "bot_prospeccion",
                            "service_label": "bot de prospeccion",
                            "closing_grade": "A",
                            "closing_score": 84,
                        },
                    )
                    store.transition(candidate_id, "approved", "reserved")
                    store.transition(candidate_id, "reserved", "browser_opened")
                    store.transition(candidate_id, "browser_opened", "submitted")
                    store.transition(candidate_id, "submitted", "confirmed")
            finally:
                store.close()
            old = (datetime.now() - timedelta(days=60)).isoformat()
            fresh = datetime.now().isoformat()
            responses.write_text(
                json.dumps(
                    {
                        phones[0]: {
                            "estado": "NO",
                            "response_reason": "contacto_equivocado",
                            "fecha": old,
                        },
                        phones[1]: {
                            "estado": "INTERESADO",
                            "response_reason": "pide_info",
                            "fecha": fresh,
                        },
                    }
                ),
                encoding="utf-8",
            )

            adjustments = service_learning_adjustments(
                db_path,
                responses,
                min_sent=5,
                learning_window_days=14,
            )

        self.assertGreater(adjustments["bot_prospeccion"], 0)


if __name__ == "__main__":
    unittest.main()
